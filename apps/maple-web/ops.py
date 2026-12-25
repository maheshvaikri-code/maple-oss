"""Named, expiring local grants for paired Observe collectors. See OPERATIONS.md."""

import argparse
import base64
import hashlib
import json
import re
import secrets
import sys
import time
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

from enterprise import _ASSETS, _folder, _slug
from gateway import Dispatch, _parse, _serve
from maple.observe import Event, Ledger, ingest
from maple.observe.__main__ import _export, _private_bytes
from observe_scores import scorecard
from ops_incidents import Incidents, WINDOW_MS
from ops_sender import stream

_ROLES = {
    "producer": {"stream"},
    "viewer": {"score"},
    "responder": {"score", "scan", "incidents", "transition"},
}


def now() -> int:
    return time.time_ns() // 1_000_000


def issue(
    root: Path,
    tenant: str,
    principal: str,
    role: str,
    path: Path,
    ttl: int,
    *,
    issued_ms: int | None = None,
) -> None:
    directory = _folder(root, tenant)
    _slug(principal)
    if role not in _ROLES or type(ttl) is not int or not 1 <= ttl <= 3600:
        raise ValueError("invalid grant")
    if (
        role == "producer"
        and len(_private_bytes(directory / (principal + ".key"), 32)) != 32
    ):
        raise ValueError("invalid signing key")
    Ledger(directory / "events.db", tenant)
    current = now()
    issued = current if issued_ms is None else issued_ms
    if type(issued) is not int or not issued <= current < issued + ttl * 1000:
        raise ValueError("invalid grant window")
    data = dict(
        tenant=tenant,
        principal=principal,
        role=role,
        token=secrets.token_hex(32),
        issued=issued,
        ttl=ttl,
    )
    _export(path, json.dumps(data).encode())


@dataclass
class Session:
    path: Path
    raw: bytes
    tenant: str
    principal: str
    role: str
    token: str
    issued: int
    expires: int
    deadline: float
    db: Ledger
    incidents: Incidents

    @classmethod
    def load(cls, root: Path, path: Path) -> "Session":
        raw = _private_bytes(path, 1024)
        data = _parse(raw)
        if set(data) != {"principal", "tenant", "role", "token", "issued", "ttl"}:
            raise ValueError("invalid grant")
        actor, tenant = _slug(data["principal"]), _slug(data["tenant"])
        role, token, issued, ttl = (
            data["role"],
            data["token"],
            data["issued"],
            data["ttl"],
        )
        if (
            role not in _ROLES
            or not re.fullmatch("[a-f0-9]{64}", token)
            or type(issued) is not int
            or type(ttl) is not int
            or not 1 <= ttl <= 3600
        ):
            raise ValueError("invalid grant")
        expires = issued + 1000 * ttl
        current = now()
        if not issued <= current < expires:
            raise ValueError("inactive grant")
        deadline = time.monotonic() + (expires - current) / 1000
        directory = _folder(root, tenant)
        if not (directory / "events.db").is_file():
            raise ValueError("missing ledger")
        return cls(
            path,
            raw,
            tenant,
            actor,
            role,
            token,
            issued,
            expires,
            deadline,
            Ledger(directory / "events.db", tenant),
            Incidents(directory, tenant),
        )

    def remaining(self) -> int:
        current = now()
        return (
            min(self.expires - current, int((self.deadline - time.monotonic()) * 1000))
            if current >= self.issued
            else 0
        )

    def authorized(self) -> bool:
        try:
            return self.remaining() > 0 and secrets.compare_digest(
                self.raw, _private_bytes(self.path, 1024)
            )
        except (OSError, ValueError):
            return False

    def window(self, width: int) -> tuple[dict, list[Event]]:
        end = now() + 1
        start = end - 2 * width
        rows = self.db.read(start, end)
        if self.db.floor_ms > start:
            raise ValueError("history unavailable")
        return scorecard(rows, self.tenant, end, width), rows

    def scan(self) -> int:
        report, rows = self.window(WINDOW_MS)
        return self.incidents.scan(report, rows)

    def signing_key(self, root: Path) -> bytes:
        key = _private_bytes(_folder(root, self.tenant) / (self.principal + ".key"), 32)
        if len(key) != 32:
            raise ValueError("invalid producer key")
        return key


def serve(root: Path, grants: list[Path], port: int) -> ThreadingHTTPServer:
    if not 1 <= len(grants) <= 32:
        raise ValueError("invalid grant count")
    sessions = [Session.load(root, p) for p in grants]
    if len({s.token for s in sessions}) != len(sessions) or len(
        {(s.tenant, s.principal) for s in sessions}
    ) != len(sessions):
        raise ValueError("duplicate identity")

    pinned: dict[tuple[str, str], bytes] = {}
    for account in sessions:
        if account.role == "producer":
            key = account.signing_key(root)
            if any(secrets.compare_digest(key, other) for other in pinned.values()):
                raise ValueError("duplicate producer key")
            pinned[(account.tenant, account.principal)] = key

    def authenticate(token: str) -> Dispatch | None:
        session = None
        for item in sessions:
            if secrets.compare_digest(token, item.token):
                session = item
        if not session or not session.authorized():
            return None
        user = session

        def dispatch(route: str, body: dict[str, Any]) -> dict[str, Any]:
            if route not in _ROLES[user.role]:
                raise PermissionError()
            if (
                route == "stream"
                and set(body) == {"batch"}
                and isinstance(body["batch"], str)
            ):
                batch = base64.b64decode(body["batch"], validate=True)
                if not 1 <= len(batch) <= 11000:
                    raise ValueError("invalid batch size")
                key = user.signing_key(root)
                if not secrets.compare_digest(
                    key, pinned[(user.tenant, user.principal)]
                ):
                    raise PermissionError()
                added = ingest(user.db, batch, producer=user.principal, key=key)
                try:
                    user.scan()
                except ValueError:
                    # Already committed. Signal an ambiguous delivery, safe to replay.
                    raise RuntimeError("scan unavailable") from None
                return {"added": added, "receipt": hashlib.sha256(batch).hexdigest()}
            if route == "score" and set(body) == {"hours"}:
                hours = body["hours"]
                if type(hours) is int and hours in (1, 24, 168):
                    report, _ = user.window(hours * 3600000)
                    if not user.authorized():
                        raise PermissionError()
                    return dict(report, expires_in_ms=user.remaining())
            if route == "scan" and not body:
                return {"opened": user.scan()}
            if route == "incidents" and not body:
                return {"items": user.incidents.list()}
            if route == "transition" and set(body) == {"id", "action"}:
                user.incidents.transition(body["id"], body["action"], user.principal)
                return {"updated": True}
            raise ValueError("invalid operation")

        return dispatch

    return _serve(
        port,
        authenticate,
        _ASSETS,
        tuple("/api/" + name for name in set.union(*_ROLES.values())),
    )


def request(port: int, token: str, action: str, data: dict) -> dict:
    conn = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        conn.request(
            "POST",
            "/api/" + action,
            json.dumps(data),
            {
                "Content-Type": "application/json",
                "Origin": f"http://127.0.0.1:{port}",
                "Authorization": "Bearer " + token,
            },
        )
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("request rejected")
        return _parse(response.read(16 * 1024 * 1024))
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    for name in (
        "issue",
        "serve",
        "stream",
        "qwen",
        "incidents",
        "scan",
        "acknowledge",
        "resolve",
    ):
        p = commands.add_parser(name, allow_abbrev=False)
        if name in ("issue", "serve"):
            p.add_argument("--root", required=True, type=Path)
        if name in ("issue", "qwen"):
            p.add_argument("--tenant", required=True)
            p.add_argument("--principal", required=True)
        if name == "issue":
            p.add_argument("--ttl", type=int, default=900)
            p.add_argument("--role", choices=list(_ROLES), required=True)
        if name == "qwen":
            p.add_argument("--output", type=Path, required=True)
            continue
        p.add_argument(
            "--grant",
            required=True,
            type=Path,
            action="append" if name == "serve" else "store",
        )
        if name == "stream":
            p.add_argument("--key", required=True, type=Path)
            p.add_argument("--port", required=True, action="append", type=int)
        elif name != "issue":
            p.add_argument("--port", type=int, default=4177)
        if name in ("acknowledge", "resolve"):
            p.add_argument("--id", required=True)
    args = parser.parse_args()
    try:
        if args.cmd == "issue":
            issue(
                args.root, args.tenant, args.principal, args.role, args.grant, args.ttl
            )
        elif args.cmd == "serve":
            with serve(args.root, args.grant, args.port) as server:
                print(f"http://127.0.0.1:{server.server_port}/", flush=True)
                server.serve_forever()
        elif args.cmd == "qwen":
            from ops_qwen import complete

            _, event = complete(
                "Classify a password reset as access or shipping. "
                "Reply with one word. /no_think",
                _slug(args.tenant),
                _slug(args.principal),
            )
            _export(args.output, (json.dumps(event.to_dict()) + "\n").encode())
            print(
                json.dumps(
                    {
                        "prompt_tokens": event.prompt_tokens,
                        "completion_tokens": event.completion_tokens,
                        "cost_nusd": event.cost_nusd,
                    }
                )
            )
        else:
            token = _parse(_private_bytes(args.grant, 1024))["token"]
            if not re.fullmatch("[a-f0-9]{64}", token):
                raise ValueError("invalid grant")
            if args.cmd == "stream":
                stream(
                    sys.stdin.buffer,
                    token,
                    args.port,
                    _private_bytes(args.key, 32),
                    lambda ack: print(json.dumps(ack), flush=True),
                )
            else:
                action = args.cmd
                body = {}
                if action in ("acknowledge", "resolve"):
                    body = {"action": action, "id": args.id}
                    action = "transition"
                print(json.dumps(request(args.port, token, action, body)))
    except KeyboardInterrupt:
        return 130
    except (
        ValueError,
        TypeError,
        OSError,
        KeyError,
        OverflowError,
        RecursionError,
        HTTPException,
    ):
        print(
            "Operations request failed. Check grants and private paths.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
