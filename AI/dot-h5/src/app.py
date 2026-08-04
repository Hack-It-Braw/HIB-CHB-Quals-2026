#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from build_model import write_model

HOST = "0.0.0.0"
PORT = 5000
APP_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(tempfile.gettempdir()) / "spectral_oracle.h5"


def current_flag() -> str:
    # GZCTF dynamic containers commonly expose the rendered flag through
    # GZCTF_FLAG. Some local launchers use FLAG instead, so support both.
    return os.environ.get("FLAG") or os.environ.get("GZCTF_FLAG") or "HIBCHB26{flag_not_configured}"


def ensure_model() -> Path:
    if not MODEL_PATH.exists():
        write_model(MODEL_PATH, current_flag())
    return MODEL_PATH


class Handler(BaseHTTPRequestHandler):
    server_version = "dot-h5/1.0"

    def log_message(self, fmt: str, *args):
        print(f"{self.client_address[0]} - {fmt % args}", flush=True)

    def send_bytes(self, status: HTTPStatus, body: bytes, content_type: str, *, filename: str | None = None) -> None:
        self.send_response(status.value)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            body = (APP_DIR / "index.html").read_bytes()
            self.send_bytes(HTTPStatus.OK, body, "text/html; charset=utf-8")
            return

        if path == "/healthz":
            body = json.dumps({"ok": True, "artifact": "spectral_oracle.h5"}).encode()
            self.send_bytes(HTTPStatus.OK, body, "application/json")
            return

        if path == "/download/spectral_oracle.h5":
            model = ensure_model()
            self.send_bytes(
                HTTPStatus.OK,
                model.read_bytes(),
                "application/x-hdf5",
                filename="spectral_oracle.h5",
            )
            return

        self.send_bytes(HTTPStatus.NOT_FOUND, b"not found\n", "text/plain; charset=utf-8")


if __name__ == "__main__":
    ensure_model()
    print(f"Serving .h5 challenge on {HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
