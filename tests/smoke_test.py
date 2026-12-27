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


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.local_assets = []
        self.external_assets = []
        self.lang = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            self.lang = values.get("lang")
        if values.get("id"):
            self.ids.add(values["id"])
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
        for target in sorted(set(internal_targets)):
            _, target_type = fetch(target)
            assert target_type in {"text/html", "text/css"}, (
                f"Unexpected local resource type for {target}: {target_type}"
            )

        assert parser.external_assets == [], (
            f"Remote assets are not allowed: {parser.external_assets}"
        )
        css_path = ROOT / "styles.css"
        css = css_path.read_text(encoding="utf-8")
        assert "@import" not in css.lower(), "Remote or imported CSS is not allowed"
        assert "url(http" not in css.lower(), "Remote CSS resources are not allowed"
        assert "https://github.com/layer-h-systems" in html, "Official GitHub link missing"
        assert "Illustrative scenario" in html, "Scenario disclaimer missing"
        assert "no registration or payment flow" in html, "Early-access limitation missing"
        assert "Layer-H Systems" in html, "Footer identity missing"
        assert "<form" not in html.lower(), "Unexpected form functionality"
        print("PASS: local HTTP page and stylesheet return successfully")
        print(f"PASS: {len(REQUIRED_SECTIONS)} required section anchors and internal links resolve")
        print("PASS: no remote assets, imported CSS, or external CSS URLs")
        print("PASS: illustrative scenario and early-access limitations are disclosed")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


if __name__ == "__main__":
    main()
