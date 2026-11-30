"""Serve the local Northstar docs fixture.

Search results are rendered here so the demo does not depend on page scripts
to list matches. The verification form still runs its own script in the browser.
"""

from __future__ import annotations

import html
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from browser_agent.catalog import rank_results

BRAND = """<svg class="mark" width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
  <rect width="22" height="22" rx="6" fill="#0f6e6e"/>
  <path fill="#f4fbfb" d="M11 3.4l1.7 4.2 4.6.4-3.5 3 1.1 4.5L11 13.4 6.1 15.5 7.2 11 3.7 8l4.6-.4z"/>
</svg>"""

ROUTES = {
    "/": ("home.html", "Northstar Docs", "nav"),
    "/index.html": ("home.html", "Northstar Docs", "nav"),
    "/releases/2-4-1-security.html": (
        "article.html",
        "2.4.1 Security Release Notes · Northstar Docs",
        "search",
    ),
    "/verify.html": ("verify.html", "Verification report · Northstar Docs", "search"),
    "/guides/getting-started.html": ("getting-started.html", "Getting started · Northstar Docs", "search"),
    "/guides/api.html": ("api.html", "API reference · Northstar Docs", "search"),
    "/releases/index.html": ("releases.html", "Releases · Northstar Docs", "search"),
    "/security/index.html": ("security.html", "Security bulletins · Northstar Docs", "search"),
}


def fixture_root() -> Path:
    override = os.environ.get("BROWSER_AGENT_FIXTURES")
    if override:
        path = Path(override)
        if (path / "pages" / "home.html").is_file():
            return path
    packaged = Path(__file__).resolve().parent / "fixtures" / "northstar"
    if (packaged / "pages" / "home.html").is_file():
        return packaged
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "fixtures" / "northstar"
        if (candidate / "pages" / "home.html").is_file():
            return candidate
    raise FileNotFoundError("Northstar fixture site not found. Run from a checkout of this repo.")


def render_page(title: str, main: str, *, header: str, search_value: str = "") -> str:
    if header == "search":
        controls = (
            '<form class="search" action="/search.html" method="get" role="search">'
            f'<input type="search" name="q" aria-label="Search documentation" '
            f'placeholder="Search documentation" value="{html.escape(search_value)}" '
            'autocomplete="off" spellcheck="false">'
            "<button type=\"submit\">Search</button></form>"
        )
    else:
        controls = (
            '<nav class="nav" aria-label="Sections">'
            '<a href="/guides/getting-started.html">Getting started</a>'
            '<a href="/releases/index.html">Releases</a>'
            '<a href="/security/index.html">Security</a>'
            "</nav>"
        )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="/css/site.css">
</head>
<body>
  <header class="top">
    <a class="brand" href="/">{BRAND}<span>Northstar</span></a>
    {controls}
  </header>
  <main>
    {main}
  </main>
  <footer class="foot">Northstar Docs · 2.4 line</footer>
</body>
</html>
"""


def render_search(query: str) -> str:
    query = query.strip()[:120]
    safe = html.escape(query)
    if not query:
        main = "<h1>Search results</h1><p class=\"lede\">Enter a query in the search box.</p>"
    else:
        hits = rank_results(query)
        if not hits:
            main = f'<h1>Search results</h1><p class="lede">No pages match "{safe}".</p>'
        else:
            cards = []
            for index, article in enumerate(hits):
                badge = '<span class="badge">Best match</span>' if index == 0 else ""
                cards.append(
                    f'<a class="result" href="{html.escape(article.href)}">'
                    f"{badge}"
                    f'<span class="result-title">{html.escape(article.title)}</span>'
                    f'<span class="result-copy">{html.escape(article.blurb)}</span>'
                    "</a>"
                )
            noun = "page" if len(hits) == 1 else "pages"
            main = (
                "<h1>Search results</h1>"
                f'<p class="meta">{len(hits)} {noun} match "{safe}".</p>'
                f'<div class="results">{"".join(cards)}</div>'
            )
    return render_page(
        "Search results · Northstar Docs",
        main,
        header="search",
        search_value=query,
    )


class DocsHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class DocsServer:
    def __init__(self, root: Path | None = None):
        self.root = root or fixture_root()
        handler = _make_handler(self.root)
        self.httpd = DocsHTTPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()

    @property
    def base_url(self) -> str:
        host, port = self.httpd.server_address[:2]
        return f"http://{host}:{port}"

    def stop(self) -> None:
        self.httpd.shutdown()
        self._thread.join(timeout=5)
        self.httpd.server_close()

    def __enter__(self) -> DocsServer:
        return self

    def __exit__(self, *_) -> None:
        self.stop()


def _make_handler(root: Path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            if path.startswith("/css/"):
                self._serve_css(path)
                return
            if path in {"/search", "/search.html"}:
                query = parse_qs(parsed.query).get("q", [""])[0]
                self._send(render_search(query), 200)
                return
            route = ROUTES.get(path)
            if route is None:
                body = render_page("Not found · Northstar Docs", "<h1>Page not found</h1>", header="nav")
                self._send(body, 404)
                return
            fragment_name, title, header = route
            fragment = (root / "pages" / fragment_name).read_text(encoding="utf-8")
            self._send(render_page(title, fragment, header=header), 200)

        def _serve_css(self, path: str) -> None:
            relative = path.removeprefix("/css/")
            if not relative or ".." in relative.split("/"):
                self._send(render_page("Not found", "<h1>Page not found</h1>", header="nav"), 404)
                return
            candidate = (root / "css" / relative).resolve()
            css_root = (root / "css").resolve()
            if css_root not in candidate.parents or not candidate.is_file():
                self._send(render_page("Not found", "<h1>Page not found</h1>", header="nav"), 404)
                return
            data = candidate.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/css; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _send(self, body: str, status: int) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return Handler
