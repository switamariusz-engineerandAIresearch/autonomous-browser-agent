import urllib.error
import urllib.request

PATCH = "NST-SEC-1842"


def fetch(site, path: str) -> tuple[int, str]:
    with urllib.request.urlopen(site.base_url + path) as response:
        return response.status, response.read().decode()


def test_home_has_one_search_box(site):
    status, body = fetch(site, "/")
    assert status == 200
    assert body.count('aria-label="Search documentation"') == 1
    assert "Search results" not in body
    assert PATCH not in body


def test_search_ranks_the_security_notes_and_hides_the_patch(site):
    status, body = fetch(site, "/search.html?q=2.4%20security%20release")
    assert status == 200
    assert body.index("2.4.1 Security Release Notes") < body.index("2.4 upgrade guide")
    assert "Best match" in body
    assert PATCH not in body


def test_article_is_the_only_page_with_the_patch(site):
    _, article = fetch(site, "/releases/2-4-1-security.html")
    assert article.count(PATCH) == 1
    assert "Submit verification" in article
    for path in (
        "/verify.html",
        "/guides/getting-started.html",
        "/guides/api.html",
        "/releases/index.html",
        "/security/index.html",
    ):
        _, body = fetch(site, path)
        assert PATCH not in body


def test_css_and_unknown_paths(site):
    with urllib.request.urlopen(site.base_url + "/css/site.css") as response:
        css = response.read().decode()
    assert ".callout" in css
    try:
        urllib.request.urlopen(site.base_url + "/missing")
    except urllib.error.HTTPError as exc:
        assert exc.code == 404
    else:
        raise AssertionError("expected a 404")
