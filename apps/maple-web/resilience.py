"""Private replicated telemetry, identity exchange and incident forwarding."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from gateway import _parse
from maple.observe import Event
from maple.observe.__main__ import _private_bytes
from ops import Session, issue, now
from ops_buffer import Buffer
from ops_hook import forward
from ops_identity import exchange
from ops_sender import _MAX_LINE


def _queue(args: argparse.Namespace) -> int:
    queue = Buffer(args.directory, args.tenant, args.producer, args.port)
    if args.cmd == "enqueue":
        key = _private_bytes(args.key, 32)
        while line := sys.stdin.buffer.readline(_MAX_LINE + 1):
            if len(line) > _MAX_LINE:
                raise ValueError("line too long")
            event = Event.from_dict(_parse(line))
            queue.enqueue(event, key)
            print(
                json.dumps(dict(event_id=event.event_id, pending=queue.pending)),
                flush=True,
            )
        return 0
    grant = _parse(_private_bytes(args.grant, 1024))
    if (grant["role"], grant["tenant"], grant["principal"]) != (
        "producer",
        args.tenant,
        args.producer,
    ):
        raise ValueError("wrong producer grant")
    result = queue.drain(grant["token"], args.limit)
    print(json.dumps(result))
    return 3 if result["pending"] else 0


def _operator(args: argparse.Namespace) -> None:
    if args.cmd == "exchange":
        # Charge provider and storage latency against the remaining lifetime.
        start = now()
        tenant, principal, role, ttl = exchange(args.config, args.credential)
        issue(args.root, tenant, principal, role, args.grant, ttl, issued_ms=start)
        return
    user = Session.load(args.root, args.grant)
    if user.role != "responder":
        raise ValueError("responder required")
    for row in user.incidents.list():
        if row["id"] == args.id and user.authorized():
            print(
                json.dumps(forward(args.config, user.tenant, row, deliver=args.deliver))
            )
            return
    raise ValueError("incident unavailable")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="cmd", required=True)
    for name in ("enqueue", "drain", "exchange", "forward"):
        p = commands.add_parser(name, allow_abbrev=False)
        if name in ("enqueue", "drain"):
            p.add_argument("--directory", type=Path, required=True)
            p.add_argument("--tenant", required=True)
            p.add_argument("--producer", required=True)
            p.add_argument("--port", type=int, action="append", required=True)
        else:
            p.add_argument("--root", type=Path, required=True)
            p.add_argument("--config", type=Path, required=True)
        if name == "enqueue":
            p.add_argument("--key", type=Path, required=True)
        else:
            p.add_argument("--grant", type=Path, required=True)
        if name == "drain":
            p.add_argument("--limit", type=int, default=20)
        if name == "exchange":
            p.add_argument("--credential", type=Path, required=True)
        if name == "forward":
            p.add_argument("--id", required=True)
            p.add_argument("--deliver", action="store_true")
    args = parser.parse_args()
    try:
        if args.cmd in ("enqueue", "drain"):
            return _queue(args)
        _operator(args)
        return 0
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        sqlite3.Error,
        RecursionError,
        OverflowError,
    ):
        print(
            f"{args.cmd} failed. Check private paths, credentials, capacity and input.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
