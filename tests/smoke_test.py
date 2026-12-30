import hashlib
import re
import struct
from html import unescape
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_SECTIONS = {
    "top",
    "problem",
    "developer-core",
    "how-it-works",
    "roadmap",
    "demonstration",
    "research",
    "early-access",
    "epistemic-core",
    "modular-architecture",
    "state-reuse",
    "swarm",
    "validation",
    "engineering-efficiency",
}
REQUIRED_METADATA = {"description", "og:title", "og:description", "og:type"}
AXIS_SHA256 = "3cb6bbb2597d3343647b845a88952a508550fdc1ca2d78a91e9de0a22e6929a5"


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.local_assets = []
        self.external_assets = []
        self.lang = None
        self.metadata = {}
        self.title_parts = []
        self.in_title = False
        self.landmarks = set()
        self.nav_labels = []
        self.heading_levels = []
        self.scripts = []
        self.text_parts = []
        self.images = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            self.lang = values.get("lang")
        if values.get("id"):
            self.ids.add(values["id"])
        if tag == "meta" and values.get("content"):
            key = values.get("name") or values.get("property")
            if key:
                self.metadata[key] = values["content"]
        if tag == "title":
            self.in_title = True
        if tag in {"header", "main", "footer"}:
            self.landmarks.add(tag)
        if tag == "nav":
            self.nav_labels.append(values.get("aria-label"))
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading_levels.append(int(tag[1]))
        if tag == "script":
            self.scripts.append(values.get("src", "inline script"))
        if tag == "img":
            self.images.append(values)
        for attribute in ("href", "src"):
            value = values.get(attribute)
            if not value:
                continue
            if tag == "a" and attribute == "href":
                self.links.append(value)
            elif tag in {"link", "script", "img", "source"}:
                if urlsplit(value).scheme or value.startswith("//"):
                    self.external_assets.append(value)
                elif urlsplit(value).path:
                    self.local_assets.append(value)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        self.text_parts.append(data)
        if self.in_title:
            self.title_parts.append(data)


def luminance(color):
    channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4
        for value in channels
    ]
    return .2126 * linear[0] + .7152 * linear[1] + .0722 * linear[2]


def contrast_ratio(foreground, background):
    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + .05) / (darker + .05)


def fetch(url):
    with urlopen(url, timeout=3) as response:
        body = response.read()
        assert response.status == 200, f"Unexpected HTTP status for {url}: {response.status}"
        return body, response.headers.get_content_type()


def main():
    handler = lambda *args, **kwargs: SimpleHTTPRequestHandler(
        *args, directory=str(ROOT), **kwargs
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}/"
    try:
        html_bytes, content_type = fetch(base)
        assert content_type == "text/html", f"Unexpected page content type: {content_type}"
        html = html_bytes.decode("utf-8")
        parser = PageParser()
        parser.feed(html)
        assert parser.lang == "en", "Document language must be English"
        assert 'href="styles.css?v=r5-engineering-efficiency-1"' in html, (
            "Stylesheet cache-busting version missing"
        )
        brand_logos = [image for image in parser.images if image.get("class") == "brand-logo"]
        assert [(image.get("width"), image.get("height")) for image in brand_logos] == [
            ("48", "48"), ("36", "36")
        ], "Header and footer AXIS logo dimensions must be 48x48 and 36x36"
        access_logos = [image for image in parser.images if image.get("class") == "access-logo"]
        assert len(access_logos) == 1, "Early-access AXIS logo must be present"
        assert (access_logos[0].get("width"), access_logos[0].get("height")) == ("58", "58"), (
            "Early-access AXIS logo must declare 58x58 dimensions"
        )
        missing = REQUIRED_SECTIONS - parser.ids
        assert not missing, f"Missing required section anchors: {sorted(missing)}"
        assert not (REQUIRED_METADATA - parser.metadata.keys()), "Required release metadata missing"
        assert parser.metadata["og:type"] == "website", "Open Graph type must be website"
        assert "Layer-H" in "".join(parser.title_parts), "Descriptive page title missing"
        assert parser.heading_levels and parser.heading_levels[0] == 1, (
            "Page must begin with an h1"
        )
        assert parser.heading_levels.count(1) == 1, "Page must contain exactly one h1"
        assert all(
            following <= current + 1
            for current, following in zip(parser.heading_levels, parser.heading_levels[1:])
        ), "Heading levels must not skip"
        assert {"header", "main", "footer"} <= parser.landmarks, "Semantic landmarks missing"
        assert "Main navigation" in parser.nav_labels, "Navigation landmark needs an accessible name"
        assert not parser.scripts, f"Scripts are not allowed: {parser.scripts}"

        internal_targets = []
        for link in parser.links:
            parts = urlsplit(link)
            if parts.scheme or parts.netloc:
                continue
            if parts.fragment:
                assert parts.fragment in parser.ids, f"Broken in-page link: {link}"
            if parts.path:
                internal_targets.append(urljoin(base, parts.path))

        internal_targets.extend(urljoin(base, asset) for asset in parser.local_assets)
        local_responses = {}
        for target in sorted(set(internal_targets)):
            body, target_type = fetch(target)
            assert target_type in {"text/html", "text/css", "text/markdown", "image/png"}, (
                f"Unexpected local resource type for {target}: {target_type}"
            )
            local_responses[urlsplit(target).path.lstrip("/")] = (body, target_type)

        report_path = "docs/engineering-efficiency-r1.md"
        assert report_path in local_responses, "Public engineering efficiency report link missing"
        report, report_type = local_responses[report_path]
        assert report_type == "text/markdown", "Public technical report must be served as Markdown"
        report_text = report.decode("utf-8").lower()
        for value in ("930,263,153", "15,937", "95.11%", "493,912,043", "4,450", "96.67%", "29.08"):
            assert value in report_text, f"Report is missing telemetry value {value}"
        assert "not a causal benchmark" in report_text
        assert "not an equivalent percentage of cost savings" in report_text
        assert "no project spending" in report_text

        assert "favicon.png" in local_responses, "Local favicon link missing"
        favicon, favicon_type = local_responses["favicon.png"]
        assert favicon_type == "image/png" and favicon.startswith(b"\x89PNG\r\n\x1a\n"), (
            "Favicon must be a valid local PNG"
        )
        logo_path = "assets/layer-h-axis.png"
        assert logo_path in local_responses, "Local AXIS logo link missing"
        logo, logo_type = local_responses[logo_path]
        assert logo_type == "image/png" and logo.startswith(b"\x89PNG\r\n\x1a\n"), (
            "AXIS logo must be a valid local PNG"
        )
        assert hashlib.sha256(logo).hexdigest() == AXIS_SHA256, (
            "Local AXIS asset does not match the approved source digest"
        )
        assert struct.unpack(">II", logo[16:24]) == (500, 500), (
            "AXIS logo dimensions must be 500x500"
        )
        assert struct.unpack(">II", favicon[16:24]) == (64, 64), (
            "Favicon dimensions must be 64x64"
        )
        assert 'sizes="64x64"' in html, "Favicon declaration must specify 64x64"
        assert html.count('class="brand-logo"') == 2, "Header and footer must use the AXIS logo"
        assert html.count('class="access-logo"') == 1, "Early access panel must use the AXIS logo"
        assert 'class="brand-name">LAYER<span class="brand-hyphen">-</span>H</span>' in html, (
            "LAYER-H wordmark must be preserved"
        )
        assert parser.external_assets == [], (
            f"Remote assets are not allowed: {parser.external_assets}"
        )
        css_path = ROOT / "styles.css"
        css = css_path.read_text(encoding="utf-8")
        surfaces = ("#0b1017", "#0c131b", "#111a25", "#121e2b", "#13212b")
        contrast_checks = []
        for token in ("muted", "dim"):
            match = re.search(rf"--{token}:\s*(#[0-9a-fA-F]{{6}})", css)
            assert match, f"Missing --{token} text color token"
            contrast_checks.extend(
                contrast_ratio(match.group(1), surface) for surface in surfaces
            )
        minimum_contrast = min(contrast_checks)
        assert minimum_contrast >= 4.5, (
            f"Secondary text palette falls below WCAG AA: {minimum_contrast:.2f}:1"
        )
        assert "@import" not in css.lower(), "Remote or imported CSS is not allowed"
        assert "url(http" not in css.lower(), "Remote CSS resources are not allowed"
        assert ":focus-visible" in css, "Visible keyboard focus styling is required"
        assert "prefers-reduced-motion: reduce" in css, "Reduced-motion support is required"
        assert "https://github.com/layer-h-systems" in html, "Official GitHub link missing"
        assert "Recorded offline demonstration" in html, "Recorded demonstration label missing"
        assert "no registration or payment flow" in html, "Early-access limitation missing"
        assert "Layer-H Systems" in html, "Footer identity missing"
        assert "<form" not in html.lower(), "Unexpected form functionality"

        page_text = " ".join(" ".join(parser.text_parts).split()).lower()
        assert "not os-level sandbox enforcement" in page_text
        assert "deliberately created unexpected file and rejected the scope result" in page_text
        assert "human acceptance remained pending" in page_text
        assert "no live service or automated ai-agent integration is connected" in page_text
        assert "not a fully automated service" in page_text
        assert "no registration flow is operational on this site" in page_text
        prohibited_claims = (
            "universal ai hallucination detection", "guaranteed correctness of generated code",
            "unrestricted autonomous execution", "untrusted-code sandboxing",
            "authenticated ai-agent authorship", "measured api cost savings",
            "quantum advantage",
        )
        assert not [claim for claim in prohibited_claims if claim in page_text]
        required_evidence = (
            "explicit task identity", "trust & provenance", "evidence verification",
            "uncertainty management", "bounded recovery", "durable execution records",
            "observed and verified", "outcomes that remain unknown", "human intent",
            "candidate & baseline", "local execution", "execution evidence",
            "human acceptance", "completion is not verification", "humans decide",
            "classical optimization", "focused testing", "working offline prototype",
            "agent integration under development", "controlled mission exchange",
            "external candidate integrity verified", "mission and original source identity matched",
            "pre-execution scope check passed", "local runtime reached passed",
            "one acceptance test passed", "zero failures", "zero errors",
            "post-execution scope check passed", "three artifact contents",
            "verified by hash and size", "recorded unexpected-file negative control",
            "manual candidate handoff", "ai coding-agent integration",
            "state reuse", "task identities match", "prompt caching",
            "development direction", "historical, scoped engineering results",
            "f6-d2 regression progression", "626 passed", "683 passed",
            "729 passed", "757 passed", "771 passed", "1 skipped",
            "49 modules", "november 2026", "14 test cases passed",
            "25 fresh-process recoveries", "offline quantum-algorithm studies",
            "physical quantum processor experiments", "evidence collection and verification",
        )
        missing_evidence = [item for item in required_evidence if item not in page_text]
        assert not missing_evidence, f"Missing technical evidence content: {missing_evidence}"
        qualifications = (
            "not a claim of universal autonomous recovery",
            "capabilities verified in specific offline engineering scopes",
            "not added together",
            "do not imply unrestricted full-repository coverage",
            "independent third-party certification",
            "no verified or production-ready swarm runtime",
            "no token-cache ratio or cost-saving benchmark",
            "no advantage claim",
        )
        missing_qualifications = [item for item in qualifications if item not in page_text]
        assert not missing_qualifications, f"Evidence qualification missing: {missing_qualifications}"
        assert not re.search(r"\b(?:97|98)\s?%", page_text), "Unsupported cache percentage present"
        assert "autonomous orchestration" in page_text and "is claimed" in page_text
        assert "not automatically selected or integrated into the developer core execution workflow" in page_text
        assert "unrestricted plugin execution" in page_text
        workflow = (
            "human intent", "candidate & baseline", "local execution",
            "execution evidence", "verification", "human acceptance",
        )
        workflow_markup = re.search(r'<ol class="workflow".*?</ol>', html, re.S)
        assert workflow_markup, "Intended workflow list missing"
        workflow_text = unescape(re.sub(r"<[^>]+>", " ", workflow_markup.group())).lower()
        workflow_positions = [workflow_text.index(step) for step in workflow]
        assert workflow_positions == sorted(workflow_positions), "Intended workflow order changed"
        observed_percentages = set(re.findall(r"\b\d+(?:\.\d+)?\s?%", page_text))
        assert observed_percentages == {"95.11%", "96.67%"}, (
            f"Unexpected percentage claims present: {sorted(observed_percentages)}"
        )
        for value in ("930,263,153", "15,937", "95.11%", "493,912,043", "4,450", "96.67%", "29.08x"):
            assert value in page_text, f"Engineering efficiency metric missing: {value}"
        assert "october 2 – december 30, 2026" in page_text
        assert "founder-provided openai analytics screenshots" in page_text
        assert "not a causal benchmark" in page_text
        assert "cache-hit rate is not cost savings" in page_text
        assert "no customer savings are guaranteed" in page_text

        for selector in (".main-nav a", ".core-card p", ".workflow-step p", ".technical-note"):
            assert selector in css, f"Typography rule missing for {selector}"
        assert ".main-nav a { font-size: 14px; }" in css
        assert "font-size: 15px; line-height: 1.7" in css
        assert "font-size: 13px; line-height: 1.7" in css
        assert "font-size: 16px; line-height: 1.75" in css
        assert ".efficiency-metrics { grid-template-columns: 1fr; gap:" in css
        assert ".efficiency-section { scroll-margin-top: 108px; }" in css
        assert all(f"max-width: {width}px" in css for width in (980, 760, 480)), (
            "Expected responsive breakpoints missing"
        )
        assert "#developer-core" in html and "#validation" in html and "#research" in html
        print("PASS: local HTTP page, stylesheet, logo, and favicon return successfully")
        print("PASS: approved 500x500 AXIS digest and derived 64x64 favicon are verified")
        print("PASS: header, footer, and early access use the AXIS asset; wordmark is preserved")
        print("PASS: all three logo dimensions and versioned stylesheet reference are declared")
        print(f"PASS: {len(REQUIRED_SECTIONS)} required section anchors and internal links resolve")
        print("PASS: release metadata, favicon, semantic landmarks, and heading order are present")
        print("PASS: visible keyboard focus and reduced-motion support are present")
        print(
            "PASS: secondary color palette meets 4.5:1 on tested surfaces "
            f"(minimum {minimum_contrast:.2f}:1)"
        )
        print("PASS: no scripts, remote assets, imported CSS, or external CSS URLs")
        print("PASS: recorded DCR-03 outcomes, negative control, and early-access limitations are disclosed")
        print("PASS: technical sections, historical results, and qualifications are present")
        print("PASS: readable typography rules and responsive breakpoints are present")
        print("PASS: only the two reported cache-hit percentages are present")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


if __name__ == "__main__":
    main()
