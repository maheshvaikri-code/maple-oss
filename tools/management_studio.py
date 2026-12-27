"""Run a private MAPLE management console. Never proxy or forward it."""

from __future__ import annotations

import argparse
import json
import os
import secrets
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import socket
from threading import BoundedSemaphore
from typing import Any

from maple._http_contract import decode_object, json_length
from maple.durable import Database, DurableError
from tools._studio_data import StudioData

_ASSETS = {
    "/": ("index.html", "text/html"),
    "/studio.js": ("studio.js", "text/javascript"),
    "/studio.css": ("studio.css", "text/css"),
}
_CSP = (
    "default-src 'none'; frame-ancestors 'none'; script-src 'self'; "
    "style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'"
)


def _browser_safe(value: object) -> bool:
    """Keep every integer exact through JSON.parse and draft serialization."""
    if isinstance(value, int):
        return abs(value) < 2**53
    if isinstance(value, dict):
        return all(_browser_safe(item) for item in value.values())
    if isinstance(value, (tuple, list)):
        return all(_browser_safe(item) for item in value)
    return True


class StudioServer(ThreadingHTTPServer):
    daemon_threads = False

    def __init__(self, data: StudioData) -> None:
        self.data = data
        self.token = secrets.token_urlsafe(32)
        self.slots = BoundedSemaphore(12)
        super().__init__(("127.0.0.1", 0), _Handler)
        self.origin = f"http://127.0.0.1:{self.server_port}"

    def verify_request(
        self, request: socket | tuple[bytes, socket], client_address: tuple[str, int]
    ) -> bool:
        return self.slots.acquire(blocking=False)

    def process_request_thread(
        self, request: socket | tuple[bytes, socket], client_address: tuple[str, int]
    ) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class _Handler(BaseHTTPRequestHandler):
    server: StudioServer
    timeout = 5

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send(self, code: int, body: bytes, media: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", media + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _local(self) -> bool:
        return self.headers.get_all("Host") == [f"127.0.0.1:{self.server.server_port}"]

    def do_GET(self) -> None:
        if not self._local():
            self._send(403, b"{}")
            return
        asset = _ASSETS.get(self.path)
        if not asset:
            self._send(404, b"{}")
            return
        name, kind = asset
        self._send(200, (Path(__file__).parent / "studio" / name).read_bytes(), kind)

    def do_POST(self) -> None:
        auth = self.headers.get_all("Authorization", [])
        if (
            not self._local()
            or self.headers.get_all("Origin") != [self.server.origin]
            or len(auth) != 1
            or not secrets.compare_digest(
                auth[0].encode(), ("Bearer " + self.server.token).encode()
            )
        ):
            self._send(403, b"{}")
            return
        try:
            size = json_length(self.headers, digits=7)
            if size > 1048576:
                raise ValueError
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError
            body = decode_object(raw, max_depth=12)
            if not _browser_safe(body):
                self._send(422, b"{}")
                return
            payload = self._action(body)
            if not _browser_safe(payload):
                self._send(422, b"{}")
                return
            result = json.dumps(payload, allow_nan=False).encode()
        except ValueError:
            self._send(400, b"{}")
        except DurableError as error:
            self._send(
                409 if error.code in ("POLICY_CONFLICT", "CHANGE_UNAVAILABLE") else 503,
                b"{}",
            )
        except Exception:
            self._send(503, b"{}")
        else:
            self._send(200, result)

    def _action(self, body: dict[str, Any]) -> object:
        source = self.server.data
        if self.path == "/api/snapshot" and not body:
            return source.snapshot()
        if (
            self.path == "/api/propose"
            and set(body) == {"draft"}
            and isinstance(body["draft"], dict)
        ):
            return {"change": source.propose(body["draft"])}
        if isinstance(body.get("change"), str):
            if self.path == "/api/inspect" and set(body) == {"change"}:
                return source.inspect(body["change"])
            if (
                self.path == "/api/decide"
                and set(body) == {"change", "approve", "confirmation"}
                and type(body["approve"]) is bool
                and isinstance(body["confirmation"], str)
            ):
                source.decide(
                    body["change"],
                    approve=body["approve"],
                    confirmation=body["confirmation"],
                )
                return {"recorded": True}
        raise ValueError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--role", choices=("author", "reviewer"), required=True)
    args = parser.parse_args()
    try:
        db = Database.from_env()
        reader = replace(
            db,
            user=os.environ["MAPLE_REPORT_USER"],
            password=os.getenv("MAPLE_REPORT_PASSWORD"),
        )
        runtime = Database(
            os.environ["MAPLE_RUNTIME_USER"],
            os.environ["MAPLE_RUNTIME_DATABASE"],
            unix_sock=os.getenv("MAPLE_RUNTIME_SOCKET"),
            host=os.getenv("MAPLE_RUNTIME_HOST"),
            port=int(os.getenv("MAPLE_RUNTIME_PORT", "5432")),
            ca=os.getenv("MAPLE_RUNTIME_CA"),
            password=os.getenv("MAPLE_RUNTIME_PASSWORD"),
        )
        data = StudioData(operator=db, reporting=reader, runtime=runtime, **vars(args))
        data.snapshot()
    except (KeyError, ValueError, DurableError):
        parser.error("Check tenant, role, reader connections and privileges.")
    with StudioServer(data) as host:
        print(host.origin, "Session key", host.token, flush=True)
        try:
            host.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
