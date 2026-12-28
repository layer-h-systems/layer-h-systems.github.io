import re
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
    "demonstration",
    "research",
    "early-access",
}
REQUIRED_METADATA = {"description", "og:title", "og:description", "og:type"}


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
            assert target_type in {"text/html", "text/css", "image/png"}, (
                f"Unexpected local resource type for {target}: {target_type}"
            )
            local_responses[urlsplit(target).path.lstrip("/")] = (body, target_type)

        assert "favicon.png" in local_responses, "Local favicon link missing"
        favicon, favicon_type = local_responses["favicon.png"]
        assert favicon_type == "image/png" and favicon.startswith(b"\x89PNG\r\n\x1a\n"), (
            "Favicon must be a valid local PNG"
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
        assert "Illustrative scenario" in html, "Scenario disclaimer missing"
        assert "no registration or payment flow" in html, "Early-access limitation missing"
        assert "Layer-H Systems" in html, "Footer identity missing"
        assert "<form" not in html.lower(), "Unexpected form functionality"
        print("PASS: local HTTP page, stylesheet, and favicon return successfully")
        print(f"PASS: {len(REQUIRED_SECTIONS)} required section anchors and internal links resolve")
        print("PASS: release metadata, favicon, semantic landmarks, and heading order are present")
        print("PASS: visible keyboard focus and reduced-motion support are present")
        print(
            "PASS: secondary color palette meets 4.5:1 on tested surfaces "
            f"(minimum {minimum_contrast:.2f}:1)"
        )
        print("PASS: no scripts, remote assets, imported CSS, or external CSS URLs")
        print("PASS: illustrative scenario and early-access limitations are disclosed")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


if __name__ == "__main__":
    main()
