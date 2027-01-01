"""Operate registered MAPLE releases from a dedicated host login."""

from __future__ import annotations

import argparse
import json
import signal
import sys
from pathlib import Path
from threading import Event
from typing import Any

from maple._http_contract import decode_object
from maple.durable import Database, DurableError
from maple.durable.graph_runtime import install_dispatch
from tools._production_gate import control, install
from tools._production_manifest import load
from tools._production_service import event, schedule


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", help="Check private manifest without connecting")
    commands.add_parser(
        "install", help="Owner only. Enroll the entire workspace and register versions"
    )
    for name in (
        "status",
        "propose",
        "approve",
        "reject",
        "pause",
        "event",
        "schedule",
    ):
        cmd = commands.add_parser(name)
        cmd.add_argument("capability")
        if name in ("event", "schedule"):
            cmd.add_argument(
                "source",
                help="Stable event stream or schedule name. JSON inputs on stdin",
            )
            if name == "schedule":
                cmd.add_argument("seconds", type=int)
                cmd.add_argument("--slots", type=int)
            else:
                cmd.add_argument("event_id", help="Stable opaque delivery ID")
        elif name != "status":
            cmd.add_argument("--revision", type=int, required=True)
    return parser


def _execute(args: argparse.Namespace) -> dict[str, Any]:
    bundle = load(args.manifest)
    action = args.command
    if action in ("validate", "install"):
        if action == "install":
            owner = Database.from_env()
            owner.install()
            install_dispatch(owner)
            install(owner, bundle.workspace)
            for item in bundle.deployments:
                item.define(owner)
        return dict(
            tenant=bundle.tenant,
            workspace=bundle.workspace,
            deployments=[
                dict(
                    capability=d.capability,
                    implementation=d.implementation,
                    fingerprint=d.plan.fingerprint,
                )
                for d in bundle.deployments
            ],
        )
    deployment = bundle.select(args.capability)
    db = Database.from_env()
    if action not in ("event", "schedule"):
        return control(db, deployment, action, getattr(args, "revision", None))
    raw = sys.stdin.buffer.read(1048577)
    if len(raw) > 1048576:
        raise ValueError
    values = decode_object(raw, max_depth=4)
    if action == "event":
        return dict(run=event(db, deployment, args.source, args.event_id, values))
    stop = Event()
    previous = signal.signal(signal.SIGTERM, lambda *_: stop.set())
    try:
        return dict(
            acknowledged=schedule(
                db,
                deployment,
                args.source,
                args.seconds,
                values,
                stop,
                max_slots=args.slots,
            )
        )
    finally:
        signal.signal(signal.SIGTERM, previous)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        print(json.dumps(_execute(args), allow_nan=False), flush=True)
        return 0
    except DurableError as exc:
        print(exc.code, file=sys.stderr)
    except (OSError, ValueError, RecursionError):
        print("INVALID_INPUT_OR_IO", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
