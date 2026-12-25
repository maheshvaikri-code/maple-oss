"""Private MAPLE Observe controller. See ENTERPRISE.md for trust and setup."""

import argparse
import json
import re
import secrets
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path
from time import monotonic, time_ns
from typing import Any

from gateway import Dispatch, _serve
from maple.observe import Ledger, ingest, sign
from maple.observe.__main__ import _export, _private_bytes
from maple.observe.ledger import _private_path
from observe_bridge import web_events
from observe_scores import scorecard

_ASSETS = {
    "/": ("public/enterprise.html", "text/html"),
    "/enterprise.css": ("public/enterprise.css", "text/css"),
    "/enterprise.js": ("public/enterprise.js", "text/javascript"),
}


def _slug(value: str) -> str:
    if not re.fullmatch("[a-z][a-z0-9_-]{0,47}", value):
        raise ValueError("invalid operator slug")
    return value


def _folder(root: Path, tenant: str) -> Path:
    # Check both directories before reading any files. Stable local paths only.
    folder = _private_path(root / _slug(tenant))
    return _private_path(folder / "events.db").parent


def collect(root: Path, tenant: str, producer: str, batch: Path) -> int:
    """Route by operator configuration only. Replays add zero events."""
    folder = _folder(root, tenant)
    key = _private_bytes(folder / (_slug(producer) + ".key"), 32)
    if len(key) != 32:
        raise ValueError("invalid producer key")
    data = _private_bytes(batch, 2 * 1024 * 1024)
    return ingest(
        Ledger(folder / "events.db", tenant), data, producer=producer, key=key
    )


def console(
    root: Path, tenants: list[str], sessions: Path, *, port: int = 4176, ttl: int = 900
) -> ThreadingHTTPServer:
    """Issue tenant-bound read sessions. No producer keys enter the server."""
    if not 1 <= len(tenants) <= 32 or len(set(tenants)) != len(tenants):
        raise ValueError("expected 1..32 distinct tenants")
    if type(ttl) is not int or not 1 <= ttl <= 3600:
        raise ValueError("invalid session lifetime")
    readers = {}
    for tenant in tenants:
        path = _folder(root, tenant) / "events.db"
        if not path.is_file():
            raise ValueError("missing tenant ledger")
        readers[secrets.token_hex(32)] = Ledger(path, tenant)

    deadline = monotonic() + ttl
    wall_end = time_ns() // 1_000_000 + ttl * 1000

    def remaining() -> int:
        return min(
            int((deadline - monotonic()) * 1000), wall_end - time_ns() // 1_000_000
        )

    def authenticate(token: str) -> Dispatch | None:
        if remaining() <= 0:
            return None
        ledger = None
        for candidate, reader in readers.items():
            if secrets.compare_digest(candidate, token):
                ledger = reader
        if ledger is None:
            return None

        def read(route: str, body: dict[str, Any]) -> dict[str, Any]:
            hours = body.get("hours")
            if (
                route != "score"
                or set(body) != {"hours"}
                or type(hours) is not int
                or hours not in (1, 24, 168)
            ):
                raise ValueError("invalid query")
            width = hours * 3_600_000
            end = time_ns() // 1_000_000
            start = end - 2 * width
            rows = ledger.read(start, end)
            # Avoid presenting a partially pruned baseline as a full window.
            if ledger.floor_ms > start:
                raise ValueError("window predates retained history")
            result = scorecard(rows, ledger.tenant, end, width)
            left = remaining()
            if left <= 0:
                raise PermissionError("expired")
            return dict(result, expires_in_ms=left)

        return read

    server = _serve(port, authenticate, _ASSETS, ("/api/score",))
    try:
        sessions.mkdir(mode=0o700)
        for token, ledger in readers.items():
            _export(sessions / (ledger.tenant + ".token"), token.encode("ascii"))
    except Exception:
        server.server_close()
        raise
    return server


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("sign-web", "collect", "serve"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        if name == "serve":
            cmd.add_argument("--tenant", required=True, action="append")
            cmd.add_argument("--session-dir", type=Path, required=True)
            cmd.add_argument("--port", type=int, default=4176)
            cmd.add_argument("--ttl", type=int, default=900)
        else:
            cmd.add_argument("--tenant", required=True)
            cmd.add_argument("--producer", required=True)
        if name == "sign-web":
            for option in ("input", "key", "output"):
                cmd.add_argument("--" + option, type=Path, required=True)
        else:
            cmd.add_argument("--root", type=Path, required=True)
        if name == "collect":
            cmd.add_argument("--batch", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "sign-web":
            events = web_events(
                _private_bytes(args.input, 65536),
                _slug(args.tenant),
                _slug(args.producer),
            )
            _export(args.output, sign(events, _private_bytes(args.key, 32)))
            print(json.dumps({"signed": len(events)}))
        elif args.command == "collect":
            print(
                json.dumps(
                    {
                        "added": collect(
                            args.root, args.tenant, args.producer, args.batch
                        )
                    }
                )
            )
        else:
            with console(
                args.root, args.tenant, args.session_dir, port=args.port, ttl=args.ttl
            ) as server:
                print(f"http://127.0.0.1:{server.server_port}/", flush=True)
                server.serve_forever()
    except KeyboardInterrupt:
        return 130
    except (ValueError, OSError, OverflowError, RecursionError):
        print(
            "Observe failed. Check scope, signature and private paths.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
