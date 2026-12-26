# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# MAPLE - Multi Agent Protocol Language Engine.
# Created by: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri).
"""Private loopback transport for Graph Designer. Never proxy this listener."""

from __future__ import annotations

import json
import math
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import socket
from threading import BoundedSemaphore
from typing import Any

from .studio import DesignerError, Studio

__all__ = ["serve"]

_MAX_BYTES = 512 * 1024
_ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/canvas.js": ("canvas.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/canvas.css": ("canvas.css", "text/css"),
}
_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
    "base-uri 'none'; form-action 'none'"
)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def _check(value: Any, depth: int = 0) -> None:
    if depth > 64:
        raise ValueError("excessive nesting")
    if isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            _check(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check(item, depth + 1)
    elif isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("non-finite number")


class _LocalServer(ThreadingHTTPServer):
    # Drain active requests before the temporary workspace is removed.
    daemon_threads = False

    def __init__(self, store: Path, port: int) -> None:
        self._maple_operations: Any = None
        self.studio = Studio(store)
        self.tokens = {
            role: secrets.token_urlsafe(32) for role in ("editor", "auditor")
        }
        self._slots = BoundedSemaphore(16)
        super().__init__(("127.0.0.1", port), _Handler)

    def verify_request(
        self, request: socket | tuple[bytes, socket], client_address: tuple[str, int]
    ) -> bool:
        return self._slots.acquire(blocking=False)

    def process_request_thread(
        self, request: socket | tuple[bytes, socket], client_address: tuple[str, int]
    ) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


class _Handler(BaseHTTPRequestHandler):
    server: _LocalServer
    timeout = 5
    _operation: Any = None

    def log_message(self, format: str, *args: object) -> None:
        # Even malformed request lines may carry credentials.
        return

    def _send(self, status: int, kind: str, content: bytes) -> None:
        self.send_response(status)
        if self._operation is not None:
            for name, value in self._operation.headers(status).items():
                self.send_header(name, value)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(content)

    def _error(self, status: int, message: str) -> None:
        self._send(status, "application/json", json.dumps({"error": message}).encode())

    def _local(self) -> bool:
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get_all("Host") != [host] or self.headers.get_all(
            "Origin", []
        ) not in ([], [f"http://{host}"]):
            self._error(403, "Use the local designer link.")
            return False
        return True

    def do_GET(self) -> None:
        if not self._local():
            return
        asset = _ASSETS.get(self.path)
        if asset is None:
            self._error(404, "Unknown asset.")
            return
        name, kind = asset
        try:
            content = (Path(__file__).parent / "static" / name).read_bytes()
        except OSError:
            self._error(500, "Designer asset unavailable.")
            return
        self._send(200, kind, content)

    def _body(self) -> dict[str, Any]:
        lengths = self.headers.get_all("Content-Length", [])
        if (
            len(lengths) != 1
            or len(lengths[0]) > 6
            or not lengths[0].isascii()
            or not lengths[0].isdigit()
            or "Transfer-Encoding" in self.headers
            or "Content-Encoding" in self.headers
            or len(self.headers.get_all("Content-Type", [])) != 1
            or self.headers.get_content_type() != "application/json"
        ):
            raise ValueError("invalid headers")
        length = int(lengths[0])
        # Read at most one byte past the limit. Closing mid-write can
        # reset the socket before the client receives the rejection.
        data = self.rfile.read(min(length, _MAX_BYTES + 1))
        if length > _MAX_BYTES:
            raise ValueError("body too large")
        if len(data) != length:
            raise ValueError("truncated request")
        body = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(body, dict) or not isinstance(body.get("op"), str):
            raise ValueError("missing operation")
        _check(body)
        return body

    def do_POST(self) -> None:
        ops = self.server._maple_operations
        if ops is None:
            return self._post()
        with ops.request("designer") as request:
            self._operation = request
            self._post()

    def _post(self) -> None:
        if not self._local():
            return
        if self.path != "/api":
            self._error(404, "Unknown endpoint.")
            return
        auth = self.headers.get_all("Authorization", [])
        for role, token in self.server.tokens.items():
            if (
                len(auth) == 1
                and auth[0].isascii()
                and secrets.compare_digest(auth[0], f"Bearer {token}")
            ):
                break
        else:
            self._error(401, "Open a current designer link.")
            return
        if self._operation is not None and not self._operation.admit(role):
            self._error(self._operation.status, "Request not admitted.")
            return
        try:
            body = self._body()
        except (ValueError, RecursionError, TimeoutError):
            self._error(400, "Send a valid JSON object up to 512 KiB.")
            return
        try:
            result = self.server.studio.request(role, body)
            payload = json.dumps(result, allow_nan=False).encode()
        except DesignerError as exc:
            self._error(403 if exc.forbidden else 400, str(exc))
            return
        except Exception:
            # Domain failures may contain paths or private input.
            self._error(500, "Designer request failed.")
            return
        self._send(200, "application/json", payload)


def serve(store: Path, port: int = 0) -> tuple[ThreadingHTTPServer, dict[str, str]]:
    """Bind a host-owned workspace. Keep role tokens private until shutdown."""
    server = _LocalServer(Path(store), port)
    return server, server.tokens.copy()
