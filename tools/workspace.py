"""Run a private, synthetic MAPLE Workspace from a development checkout."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import socket
from threading import BoundedSemaphore, Lock, Thread
from time import time_ns
from typing import TYPE_CHECKING, Any

from maple._http_contract import decode_object, json_length
from maple.durable import DurableError
from maple.observe import Event, summarize
from tools._workspace_agui import answer, events, parse, parse_turn, turn_events
from tools._workspace_state import Conflict, Workspace

if TYPE_CHECKING:
    from tools._workspace_team import Team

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
    """One private listener. Team keys are bound to explicit tenant principals."""

    daemon_threads = False

    def __init__(
        self, directory: Path | None = None, *, team: Team | None = None
    ) -> None:
        self.team = team
        self.tenant_metrics: dict[str, _Metrics] = {}
        self.tokens: dict[str, str]
        if team:
            from tools._workspace_team import MEMBERS, TENANTS

            if directory is not None:
                raise ValueError("choose one store")
            self.tokens = {
                f"{t}.{m}": secrets.token_urlsafe(32) for t in TENANTS for m in MEMBERS
            }
            self.tenant_metrics = {t: _Metrics() for t in TENANTS}
        else:
            self.tokens = {r: secrets.token_urlsafe(32) for r in ("author", "reviewer")}
        self.persistent = directory is not None or team is not None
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
            mode = {"persistent": self.server.persistent}
            if self.server.team:
                mode["team"] = True
            return self._json(200, mode)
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
        team = self.server.team
        tenant, _, actor = role.partition(".")
        if team:
            from tools._workspace_pg import _role

            role = _role(actor)
            self.metrics = self.server.tenant_metrics[tenant]
        size = json_length(self.headers, digits=5)
        if not 0 < size <= 16384:
            raise ValueError
        data = self.rfile.read(size)
        if len(data) != size:
            raise ValueError
        body = decode_object(data, max_depth=8)
        workspace = self.server.workspace
        if self.path == "/metrics" and not body:
            return self._json(200, self.metrics.snapshot())
        if self.path == "/state" and not body:
            return self._json(
                200, team.read(tenant, actor) if team else workspace.state(role)
            )
        if self.path == "/decision":
            result = (
                team.read(tenant, actor, body) if team else workspace.decide(role, body)
            )
            self.metrics.record("ok", False)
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
        if team:
            item, self.lookup = team.turn(tenant, actor, thread, run, question, parent)
        else:
            self.lookup = True
            item = workspace.create(
                role, thread, run, question, *answer(question), parent
            )
        frames = tuple(
            turn_events(item, parent) if self.path == "/turn" else events(item)
        )
        self.metrics.record("ok" if item["source"] else "miss", self.lookup)
        self._headers(200, "text/event-stream")
        self.end_headers()
        for frame in frames:
            self.wfile.write(frame)
            self.wfile.flush()

    def do_POST(self) -> None:
        self.metrics = self.server.metrics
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
        except (OSError, DurableError):
            status, code = 503, "unavailable"
        if self.path in ("/agent", "/turn", "/decision"):
            self.metrics.record("error", self.lookup)
        self._json(status, {"error": code})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--store",
        type=Path,
        help="Existing dedicated private POSIX directory (0700) for synthetic reviews",
    )
    parser.add_argument(
        "--team", action="store_true", help="Use the private PostgreSQL team lab"
    )
    parser.add_argument(
        "--init-team", action="store_true", help="Install the team lab schema"
    )
    parser.add_argument(
        "--qwen",
        nargs="?",
        const="qwen3-8b",
        choices=("qwen3-8b", "qwen3-1.7b"),
        help="Enable a specific local Qwen model for team replies",
    )
    parser.add_argument(
        "--rates",
        nargs=2,
        type=int,
        metavar=("INPUT", "OUTPUT"),
        help="Estimated nanoUSD per token",
    )
    args = parser.parse_args()
    if (args.team and args.store is not None) or (
        (args.init_team or args.qwen) and not args.team
    ):
        parser.error("team options require --team without --store")
    if args.rates and (
        not args.qwen or any(not 0 <= rate <= 1_000_000_000 for rate in args.rates)
    ):
        parser.error("rates require --qwen and values between 0 and 1000000000")
    try:
        team = None
        if args.team:
            from tools._workspace_team import Team

            team = Team.open(
                args.init_team, args.qwen, tuple(args.rates) if args.rates else None
            )
        with ExitStack() as stack:
            server = stack.enter_context(Server(args.store, team=team))
            details: dict[str, Any] = {"url": "http://" + server.host}
            if team:
                from tools._workspace_team import MEMBERS, TENANTS, Reader
                from tools.management_studio import StudioServer

                tenants = {}
                for tenant in TENANTS:
                    studio = stack.enter_context(
                        StudioServer(Reader(team.store, tenant))
                    )
                    _start(stack, studio)
                    tenants[tenant] = {
                        **{
                            member: server.tokens[f"{tenant}.{member}"]
                            for member in MEMBERS
                        },
                        "studio": {"url": studio.origin, "key": studio.token},
                    }
                details["tenants"] = tenants
            else:
                details.update(server.tokens)
            _start(stack, server)
            print(json.dumps(details), flush=True)
            sys.stdin.readline()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, DurableError):
        raise SystemExit(
            "Workspace unavailable. Check the private store, database and local ports."
        ) from None


def _start(stack: ExitStack, listener: ThreadingHTTPServer) -> None:
    worker = Thread(target=listener.serve_forever, args=(0.1,))
    worker.start()
    stack.callback(worker.join)
    stack.callback(listener.shutdown)


if __name__ == "__main__":
    main()
