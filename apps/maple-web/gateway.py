"""Dedicated loopback origin for the optional connected MAPLE Web pilot."""

import json
import re
import secrets
from collections import deque
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import socket
from threading import BoundedSemaphore, Lock
from time import monotonic
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from web_sessions import Sessions

Dispatch = Callable[[str, dict[str, Any]], dict[str, Any]]

__all__ = ["create_server", "platform_server"]

_ROOT = Path(__file__).resolve().parent
_OBSERVE = "evaluate observe panel history types local protocol agents"
_MODULES = "app checks worker runtime widget " + _OBSERVE
_ASSETS = {
    "/": ("public/index.html", "text/html"),
    "/observe.css": ("public/observe.css", "text/css"),
    "/style.css": ("public/style.css", "text/css"),
    "/widget.css": ("public/widget.css", "text/css"),
    **{
        f"/dist/{name}.js": (f"dist/{name}.js", "text/javascript")
        for name in _MODULES.split()
    },
}
_MARKER = b'<meta name="maple-gateway" content="enabled">'
_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "worker-src 'self'; connect-src 'self'; base-uri 'none'; "
    "object-src 'none'; frame-ancestors 'none'; form-action 'none'"
)
_JSON = "application/json"
_MAX_BYTES = 16384
_PER_MINUTE = 60


def _unique(pairs: list[tuple[str, object]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate keys")
    return result


def _check_depth(value: object, depth: int = 0) -> None:
    if depth > 32:
        raise ValueError("too deeply nested")
    if isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            _check_depth(child, depth + 1)


def _parse(data: bytes) -> dict[str, Any]:
    body = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(body, dict):
        raise ValueError("object required")
    _check_depth(body)
    # Includes numeric overflow (1e999) and escaped unpaired surrogates.
    json.dumps(body, allow_nan=False, ensure_ascii=False).encode("utf-8")
    return body


class _Server(ThreadingHTTPServer):
    _maple_operations: Any = None

    """Bound active sockets before creating threads, including idle clients."""

    daemon_threads = False

    def __init__(self, port: int, handler: type[BaseHTTPRequestHandler]):
        self.slots = BoundedSemaphore(16)
        super().__init__(("127.0.0.1", port), handler)

    def process_request(
        self, request: socket | tuple[bytes, socket], client_address: tuple[Any, ...]
    ) -> None:
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(
        self, request: socket | tuple[bytes, socket], client_address: tuple[Any, ...]
    ) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


def create_server(
    token: str,
    *,
    port: int = 4174,
    dispatch: Callable[[str, dict[str, Any]], dict[str, Any]],
    ttl_seconds: int = 900,
) -> ThreadingHTTPServer:
    """Bind one session. Dispatch must be thread-safe and bound downstream I/O."""
    if not re.fullmatch("[a-f0-9]{64}", token):
        raise ValueError("expected a 64-character lowercase hex token")
    if type(ttl_seconds) is not int or ttl_seconds <= 0:
        raise ValueError("expected a positive lifetime")
    expires = monotonic() + ttl_seconds

    def authenticate(value: str) -> Dispatch | None:
        if secrets.compare_digest(value, token) and monotonic() < expires:
            return dispatch
        return None

    return _serve(
        port, authenticate, _ASSETS, ("/api/ask", "/api/submit", "/api/status")
    )


def platform_server(sessions: "Sessions", *, port: int = 4175) -> ThreadingHTTPServer:
    """Expose only the versioned catalog API and the trusted SDK assets."""
    assets = {
        "/": ("public/platform.html", "text/html"),
        "/observe.css": ("public/observe.css", "text/css"),
        "/platform.css": ("public/platform.css", "text/css"),
    }
    for name in ("agent-worker", "outbox", "sdk", "platform", *_OBSERVE.split()):
        assets[f"/dist/{name}.js"] = (f"dist/{name}.js", "text/javascript")
    return _serve(
        port,
        sessions.authenticate,
        assets,
        ("/api/v1/session", "/api/v1/submit", "/api/v1/status"),
    )


def _serve(
    port: int,
    authenticate: Callable[[str], Dispatch | None],
    assets: dict[str, tuple[str, str]],
    routes: tuple[str, ...],
) -> ThreadingHTTPServer:
    calls: deque[float] = deque()
    lock = Lock()
    workers = BoundedSemaphore(4)

    def admit() -> bool:
        with lock:
            now = monotonic()
            while calls and calls[0] <= now - 60:
                calls.popleft()
            if len(calls) >= _PER_MINUTE:
                return False
            calls.append(now)
            return True

    class Handler(BaseHTTPRequestHandler):
        _operation: Any = None

        timeout = 5

        def handle(self) -> None:
            try:
                super().handle()
            except ConnectionError:
                # Navigating away or cancelling fetch closes the client socket.
                self.close_connection = True

        def log_message(self, format: str, *args: object) -> None:
            """Never log request data."""

        def _respond(self, status: int, data: bytes, mime: str = _JSON) -> None:
            self.send_response_only(status)
            if self._operation is not None:
                for name, value in self._operation.headers(status).items():
                    self.send_header(name, value)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", _POLICY)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Referrer-Policy", "no-referrer")
            if status == 429 and not (self._operation and self._operation.delay):
                self.send_header("Retry-After", "60")
            if status == 401:
                self.send_header("WWW-Authenticate", "Bearer")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def send_error(
            self, code: int, message: str | None = None, explain: str | None = None
        ) -> None:
            status = HTTPStatus(405 if code == 501 else code)
            error = {"code": status.name, "message": status.phrase, "details": {}}
            self._respond(status, json.dumps({"error": error}).encode())

        def parse_request(self) -> bool:
            if not super().parse_request():
                return False
            if self.headers.defects or self.headers.get_all("Host") != [host]:
                self.send_error(403)
                return False
            # BaseHTTPRequestHandler normalizes leading slashes.
            if self.requestline.split()[1] != self.path:
                self.send_error(404)
                return False
            return True

        def do_GET(self) -> None:
            asset = assets.get(self.path)
            if not asset:
                return self.send_error(404)
            filename, mime = asset
            try:
                data = (_ROOT / filename).read_bytes()
            except OSError:
                return self.send_error(404)
            if self.path == "/":
                data = data.replace(b"</head>", _MARKER + b"</head>", 1)
            self._respond(200, data, mime)

        def do_POST(self) -> None:
            ops = server._maple_operations
            if ops is None:
                return self._post()
            with ops.request("web") as request:
                self._operation = request
                self._post()

        def _post(self) -> None:
            if self.path not in routes:
                return self.send_error(404)
            if self.headers.get_all("Origin") != [f"http://{host}"]:
                return self.send_error(403)
            auth = self.headers.get_all("Authorization", [])
            if len(auth) != 1 or not re.fullmatch("Bearer [a-f0-9]{64}", auth[0]):
                return self.send_error(401)
            token = auth[0][7:]
            if authenticate(token) is None:
                return self.send_error(401)
            if self._operation is not None and not self._operation.admit("gateway"):
                return self.send_error(self._operation.status)
            if not admit():
                return self.send_error(429)
            if self.headers.get_all("Content-Type") != [_JSON]:
                return self.send_error(415)
            if any(
                name in self.headers
                for name in ("Content-Encoding", "Transfer-Encoding", "Expect")
            ):
                return self.send_error(400)
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or not re.fullmatch("[0-9]{1,10}", lengths[0]):
                return self.send_error(400)
            size = int(lengths[0])
            if size > _MAX_BYTES:
                return self.send_error(413)
            data = self.rfile.read(size)
            if len(data) != size:
                return self.send_error(400)
            try:
                body = _parse(data)
            except (ValueError, RecursionError):
                return self.send_error(400)
            dispatch = authenticate(token)
            if dispatch is None:
                return self.send_error(401)
            if not workers.acquire(blocking=False):
                return self.send_error(429)
            try:
                result = dispatch(self.path.removeprefix("/api/"), body)
            except PermissionError:
                return self.send_error(403)
            except ValueError:
                return self.send_error(400)
            except Exception:
                return self.send_error(503)
            finally:
                workers.release()
            try:
                if not isinstance(result, dict):
                    return self.send_error(503)
                output = json.dumps(result, allow_nan=False).encode()
            except (ValueError, TypeError, RecursionError):
                return self.send_error(503)
            self._respond(200, output)

    server = _Server(port, Handler)
    host = f"127.0.0.1:{server.server_port}"
    return server
