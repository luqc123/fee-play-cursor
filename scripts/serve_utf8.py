#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static server that always announces UTF-8 for text-like files."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHARSET_TYPES = {
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml; charset=utf-8",
}


class Utf8Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        **getattr(SimpleHTTPRequestHandler, "extensions_map", {}),
        ".md": "text/markdown",
        ".json": "application/json",
        ".csv": "text/csv",
    }

    def guess_type(self, path):
        ext = Path(path).suffix.lower()
        if ext in CHARSET_TYPES:
            return CHARSET_TYPES[ext]
        typ = super().guess_type(path)
        if isinstance(typ, tuple):
            typ = typ[0]
        if typ and typ.startswith("text/") and "charset=" not in typ:
            return f"{typ}; charset=utf-8"
        return typ

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    handler = partial(Utf8Handler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"Serving {ROOT} at http://127.0.0.1:{args.port}/public/")
    print("Text files are served with charset=utf-8")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
