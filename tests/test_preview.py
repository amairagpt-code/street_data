"""Verify local routing without binding a port or reading crash records."""

from tornado.httputil import HTTPServerRequest, RequestStartLine
from tornado.web import Application, StaticFileHandler

from preview import HOMEPAGE, homepage_routes


def test_homepage_and_assets():
    site = Application(homepage_routes())
    for path in ["/", "/robots.txt", "/sitemap.xml", "/crashes-2024-800.webp"]:
        route = site.find_handler(
            HTTPServerRequest(start_line=RequestStartLine("GET", path, "HTTP/1.0"))
        )
        assert route.handler_class is StaticFileHandler
        assert route.handler_kwargs["path"] == str(HOMEPAGE)
        assert route.handler_kwargs["default_filename"] == "index.html"
    assert 'href="/app"' in (HOMEPAGE / "index.html").read_text()


def test_homepage_does_not_capture_map_or_private_files():
    site = Application(homepage_routes())
    for path in [
        "/app",
        "/app/ws",
        "/static/js/bokeh.min.js",
        "/fars_cache.parquet",
        "/app.py",
        "/.env",
    ]:
        route = site.find_handler(
            HTTPServerRequest(start_line=RequestStartLine("GET", path, "HTTP/1.0"))
        )
        assert route.handler_class is not StaticFileHandler
