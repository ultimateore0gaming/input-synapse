#!/usr/bin/env python3
"""Input Synapse web UI.

A tiny, dependency-free local web server that exposes the existing
``isynapse_cli`` JSON protocol and serves a responsive PWA-style frontend.

Run it manually whenever you want it (nothing is installed as a service):

    python3 webapp/isynapse_web.py

Then open the printed URL. Stop with Ctrl+C.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import socket
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

import isynapse_cli  # noqa: E402

STATIC = ROOT / "static"
TOKEN = ""


def lan_urls(port: int) -> list[str]:
    ips: set[str] = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    for probe in ("1.1.1.1", "8.8.8.8"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect((probe, 80))
                ips.add(sock.getsockname()[0])
        except OSError:
            continue
    return [
        f"http://{ip}:{port}/"
        for ip in sorted(ips)
        if not ip.startswith("127.") and not ip.startswith("0.")
    ]


class Handler(BaseHTTPRequestHandler):
    server_version = "InputSynapse/1.0"

    def log_message(self, fmt, *args):  # noqa: D401 - quieter default logging
        sys.stderr.write("  %s\n" % (fmt % args))

    # -- helpers -------------------------------------------------------------
    def _send(self, status, body: bytes, content_type: str):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _authorised(self, query: dict) -> bool:
        if not TOKEN:
            return True
        supplied = self.headers.get("X-Token") or (query.get("token") or [""])[0]
        return supplied == TOKEN

    def _stop_server(self):
        time.sleep(0.4)
        sys.stderr.write("\n  shutdown requested from web UI\n")
        self.server.shutdown()

    def _static_path(self, path: str) -> Path | None:
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        candidate = (STATIC / rel).resolve()
        try:
            candidate.relative_to(STATIC.resolve())
        except ValueError:
            return None
        return candidate if candidate.is_file() else None

    # -- routes --------------------------------------------------------------
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api":
            self._json(HTTPStatus.METHOD_NOT_ALLOWED,
                       {"ok": False, "error": "use POST for /api"})
            return
        if parsed.path == "/health":
            self._json(HTTPStatus.OK, {"ok": True})
            return
        target = self._static_path(parsed.path)
        if target is None:
            self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "not found"})
            return
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix == ".webmanifest":
            ctype = "application/manifest+json"
        if target.suffix == ".js":
            ctype = "text/javascript"
        self._send(HTTPStatus.OK, target.read_bytes(), ctype)

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if parsed.path != "/api":
            self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "not found"})
            return
        if not self._authorised(query):
            self._json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "bad token"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            request = json.loads(raw.decode("utf-8"))
            if not isinstance(request, dict):
                raise ValueError("request must be an object")
        except (ValueError, UnicodeDecodeError) as exc:
            self._json(HTTPStatus.BAD_REQUEST,
                       {"ok": False, "error": f"invalid request: {exc}"})
            return
        try:
            if request.get("action") == "shutdown":
                self._json(HTTPStatus.OK, {"ok": True, "stopping": True})
                threading.Thread(target=self._stop_server, daemon=True).start()
                return
            response = isynapse_cli.handle(request)
        except Exception as exc:  # noqa: BLE001 - report to the UI
            response = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        self._json(HTTPStatus.OK, response)


def main(argv: list[str] | None = None) -> int:
    global TOKEN
    sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description="Input Synapse local web UI")
    parser.add_argument("--host", default="0.0.0.0",
                        help="bind address (default: 0.0.0.0 for phone access)")
    parser.add_argument("--port", type=int, default=8737,
                        help="port to listen on (default: 8737)")
    parser.add_argument("--token", default=os.environ.get("ISYN_WEB_TOKEN", ""),
                        help="optional shared token required by the API")
    parser.add_argument("--config", default="",
                        help="override input-remapper config dir")
    args = parser.parse_args(argv)

    if args.config:
        os.environ["INPUT_SYNAPSE_CONFIG"] = os.path.expanduser(args.config)
    TOKEN = args.token or ""

    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print("Input Synapse web UI")
    print(f"  local:   http://127.0.0.1:{args.port}/")
    for url in lan_urls(args.port):
        print(f"  network: {url}")
    print(f"  config:  {isynapse_cli.config_dir()}")
    print(f"  control: {isynapse_cli.control_bin()}")
    if TOKEN:
        print("  token:   required (append ?token=... to the URL once)")
    print("  press Ctrl+C to stop")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
