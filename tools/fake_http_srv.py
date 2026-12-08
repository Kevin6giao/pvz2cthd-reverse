#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Loopback fake server for the PvZ2 client, run on the PC.

Pairs with the URL rewrite in AndroidHttpTransaction.<init>:
    http://<host>/path   ->   http://127.0.0.1:8099/<host>/path

so the original host arrives as the first path segment and one replace covers every
endpoint. Reach it from the phone with:

    adb reverse tcp:8099 tcp:8099

Response bodies come from work/fake/ (built by tools/sd_build.py):
    resp_v202_sd.bin   cloud.pvz2android.*
    resp_shop.bin      pvz-shop*
    resp_empty.bin     everything else  <- StructuredData {"r":0}

Every hit is logged with method, path, body length and the first bytes of the body, so
the request side can be reconstructed too.

Run:
    python tools/fake_http_srv.py            # listens on 127.0.0.1:8099
"""
import pathlib
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8099
BASE = pathlib.Path(__file__).resolve().parent.parent / "work" / "fake"
LOG = pathlib.Path(__file__).resolve().parent.parent / "work" / "fake_http_srv.log"


def pick(path: str) -> str:
    if "cloud.pvz2android" in path:
        return "resp_v202_sd.bin"
    if "pvz-shop" in path:
        return "resp_shop.bin"
    return "resp_empty.bin"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _serve(self, method):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        name = pick(self.path)
        try:
            data = (BASE / name).read_bytes()
        except OSError:
            data = b""
        line = (f"{method} {self.path}\n"
                f"    req_body={len(body)}B  -> {name} ({len(data)}B)\n")
        try:
            snippet = body[:200].decode("utf-8", "replace").replace("\r", "").replace("\n", " | ")
            line += f"    body[:200]={snippet}\n"
        except Exception:
            pass
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line)
        print(line, end="", flush=True)

        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_GET(self):
        self._serve("GET")

    def do_POST(self):
        self._serve("POST")

    def do_PUT(self):
        self._serve("PUT")


def main():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"[+] fake http server on 127.0.0.1:{PORT}  base={BASE}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
