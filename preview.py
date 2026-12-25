"""Loopback-only preview of the static homepage and the Bokeh map."""

import os
import re
from pathlib import Path

from bokeh.server.server import Server
from tornado.web import StaticFileHandler

from app import build_app

ROOT = Path(__file__).resolve().parent
HOMEPAGE = ROOT / "homepage"


def homepage_routes():
    # Reserve /app and /static for Bokeh. Only serve the homepage's public assets.
    names = [
        re.escape(path.name)
        for path in HOMEPAGE.iterdir()
        if path.is_file()
        and not path.is_symlink()
        and path.suffix in {".webp", ".svg", ".png", ".html", ".txt", ".xml"}
    ]
    assets = "|".join(sorted(names))
    return [
        (
            rf"/((?:{assets})?)",
            StaticFileHandler,
            {"path": str(HOMEPAGE), "default_filename": "index.html"},
        )
    ]


def main():
    os.environ.setdefault("FARS_CACHE_PATH", str(ROOT / "fars_cache.parquet"))
    server = Server(
        {"/app": build_app},
        address="127.0.0.1",
        port=5006,
        use_index=False,
        extra_patterns=homepage_routes(),
    )
    server.start()
    print("Homepage http://127.0.0.1:5006/\nMap http://127.0.0.1:5006/app", flush=True)
    server.io_loop.start()


if __name__ == "__main__":
    main()
