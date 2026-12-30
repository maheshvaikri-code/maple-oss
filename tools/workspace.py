"""Run a private, synthetic MAPLE Workspace from a development checkout."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import socket
from threading import BoundedSemaphore, Lock, Thread
from time import time_ns
from typing import Any

from maple._http_contract import decode_object, json_length
from maple.observe import Event, summarize
from tools._workspace_agui import answer, events, parse, parse_turn, turn_events
from tools._workspace_state import Conflict, Workspace

_ROOT = Path(__file__).resolve().parents[1]
_APP = _ROOT / "apps" / "maple-workspace"
_LOGO = _ROOT / "assets"
_FILES = {
    "/": ("text/html", _APP / "index.html"),
    "/workspace.css": ("text/css", _APP / "workspace.css"),
    "/workspace.js": ("text/javascript", _APP / "workspace.js"),
    "/logo-light.png": ("image/png", _LOGO / "MAPLE-MuseoModerno-white.png"),
    "/logo-dark.png": ("image/png", _LOGO / "MAPLE-MuseoModerno-dark.png"),
}


class _Metrics:
    """Fold Observe metadata into session totals without retaining request data."""

    def __init__(self) -> None:
        self.lock = Lock()
        self.totals = dict(requests=0, errors=0, lookups=0)

    def record(self, status: str, lookup: bool) -> None:
        identity = secrets.token_hex(16)
        event = Event(
            "lab",
            "workspace",
            identity,
            identity,
            time_ns() // 1_000_000,
            "retrieval" if lookup else "workflow",
            status,
            "support",
        )
        report = summarize([event])
        with self.lock:
            self.totals["requests"] += report["count"]
            self.totals["errors"] += report["errors"]
            self.totals["lookups"] += (
                report["by_kind"].get("retrieval", {}).get("count", 0)
            )

    def snapshot(self) -> dict[str, int]:
        with self.lock:
            return self.totals.copy()


class Server(ThreadingHTTPServer):
    """A single pair of roles and one bounded inbox per launcher."""

    daemon_threads = False

    def __init__(self, directory: Path | None = None) -> None:
        self.tokens = {r: secrets.token_urlsafe(32) for r in ("author", "reviewer")}
        self.persistent = directory is not None
        self.metrics = _Metrics()
        self.assets = {k: (mime, p.read_bytes()) for k, (mime, p) in _FILES.items()}
        self.slots = BoundedSemaphore(16)
        self.workspace = Workspace(directory)
        try:
            super().__init__(("127.0.0.1", 0), _Handler)
        except OSError:
            self.workspace.close()
            raise
        self.host = f"127.0.0.1:{self.server_port}"

    def server_close(self) -> None:
        super().server_close()
        self.workspace.close()

    def verify_request(
        self, request: socket | tuple[bytes, socket], client_address: Any
    ) -> bool:
        return self.slots.acquire(blocking=False)

    def process_request_thread(
        self, request: socket | tuple[bytes, socket], client_address: Any
    ) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class _Handler(BaseHTTPRequestHandler):
    server: Server
    timeout = 5

    def log_message(self, format: str, *args: Any) -> None:
        # Even the request target could contain a mistakenly pasted key.
        pass

    def _headers(self, status: int, mime: str) -> None:
        self.send_response_only(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "img-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
            "form-action 'none'; base-uri 'none'",
        )

    def _json(self, status: int, data: dict[str, Any]) -> None:
        data_bytes = json.dumps(data).encode()
        self._headers(status, "application/json")
        self.send_header("Content-Length", str(len(data_bytes)))
        self.end_headers()
        self.wfile.write(data_bytes)

    def _local(self) -> bool:
        host = self.server.host
        return (
            self.headers.get_all("Host") == [host]
            and self.headers.get_all("Origin") in (None, ["http://" + host])
            and self.headers.get_all("Sec-Fetch-Site")
            in (None, ["none"], ["same-origin"])
        )

    def do_GET(self) -> None:
        if not self._local():
            return self._json(403, {"error": "denied"})
        if self.path == "/mode":
            return self._json(200, {"persistent": self.server.persistent})
        asset = self.server.assets.get(self.path)
        if not asset:
            return self._json(404, {"error": "invalid"})
        mime, data = asset
        self._headers(200, mime if mime == "image/png" else mime + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(data)

    def _role(self) -> str:
        auth = self.headers.get_all("Authorization")
        if self._local() and auth and len(auth) == 1 and auth[0].isascii():
            for role, token in self.server.tokens.items():
                if secrets.compare_digest(auth[0], "Bearer " + token):
                    return role
        raise PermissionError

    def _post(self) -> None:
        role = self._role()
        size = json_length(self.headers, digits=5)
        if not 0 < size <= 16384:
            raise ValueError
        data = self.rfile.read(size)
        if len(data) != size:
            raise ValueError
        body = decode_object(data, max_depth=8)
        workspace = self.server.workspace
        if self.path == "/metrics" and not body:
            return self._json(200, self.server.metrics.snapshot())
        if self.path == "/state" and not body:
            return self._json(200, workspace.state(role))
        if self.path == "/decision":
            result = workspace.decide(role, body)
            self.server.metrics.record("ok", False)
            return self._json(200, result)
        if self.path not in ("/agent", "/turn"):
            raise ValueError
        if role != "author":
            raise PermissionError
        if self.path == "/turn":
            thread, run, question, parent = parse_turn(body)
        else:
            thread, run, question = parse(body)
            parent = None
        self.lookup = True
        item = workspace.create(role, thread, run, question, *answer(question), parent)
        frames = tuple(
            turn_events(item, parent) if self.path == "/turn" else events(item)
        )
        self.server.metrics.record("ok" if item["source"] else "miss", True)
        self._headers(200, "text/event-stream")
        self.end_headers()
        for frame in frames:
            self.wfile.write(frame)
            self.wfile.flush()

    def do_POST(self) -> None:
        self.lookup = False
        try:
            return self._post()
        except PermissionError as exc:
            # Filesystem permission failures have an errno. Role refusals do not.
            if exc.errno is None:
                status, code = 403, "denied"
            else:
                status, code = 503, "unavailable"
        except ValueError:
            status, code = 400, "invalid"
        except Conflict:
            status, code = 409, "conflict"
        except OverflowError:
            status, code = 429, "capacity"
        except (ConnectionError, TimeoutError):
            return
        except OSError:
            status, code = 503, "unavailable"
        if self.path in ("/agent", "/turn", "/decision"):
            self.server.metrics.record("error", self.lookup)
        self._json(status, {"error": code})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--store",
        type=Path,
        help="Existing dedicated private POSIX directory (0700) for synthetic reviews",
    )
    args = parser.parse_args()
    try:
        listener = Server(args.store)
    except (OSError, ValueError):
        raise SystemExit(
            "Workspace unavailable. Check local port access and store ownership, "
            "permissions, lock and contents."
        ) from None
    with listener as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            print(
                json.dumps({"url": "http://" + server.host, **server.tokens}),
                flush=True,
            )
            sys.stdin.readline()
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
