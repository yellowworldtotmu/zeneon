#!/usr/bin/env python3
"""Local name server for Zeneon single-origin deployments.

The patched 2021 Rec Room client asks its RecNet name server
(http://127.0.0.1:0080/# after the metadata bootstrap patch) where every
service lives. Point that request at this tiny listener and it returns the
service map for a Zeneon server running in single-origin mode, so every
service URL is under <server>/__dn/<service> and no wildcard DNS is needed.

Example (local server on port 8080):
    python tools/zeneon-name-server.py --server http://127.0.0.1:8080 --port 80
"""
from __future__ import annotations

import argparse
import http.server
import sys
import urllib.request


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--server", default="http://127.0.0.1:8080",
                    help="Base URL of the Zeneon server (default: %(default)s)")
    ap.add_argument("--listen", default="127.0.0.1",
                    help="Address to bind (default: %(default)s)")
    ap.add_argument("--port", type=int, default=80,
                    help="Port to bind (default: %(default)s)")
    args = ap.parse_args()

    base = args.server.rstrip("/")
    map_url = base + "/__dn/ns/"
    try:
        with urllib.request.urlopen(map_url, timeout=10) as resp:
            body = resp.read()
    except Exception as exc:  # noqa: BLE001 - startup diagnostics
        print(f"name-server: could not fetch service map from {map_url}: {exc}", file=sys.stderr)
        return 1

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - stdlib naming
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            print(f"name-server: {self.client_address[0]} {self.path} -> service map ({len(body)} bytes)", flush=True)

        def do_POST(self) -> None:  # noqa: N802
            self.do_GET()

        def log_message(self, fmt: str, *a) -> None:  # keep output on one tidy line
            return

    srv = http.server.HTTPServer((args.listen, args.port), Handler)
    print(f"name-server: serving Zeneon service map on http://{args.listen}:{args.port}/ "
          f"(services under {base}/__dn/)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
