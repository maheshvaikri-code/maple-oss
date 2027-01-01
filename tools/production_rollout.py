"""Prepare and verify private campaigns, then promote one workspace at a time."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from maple.durable import Database, DurableError
from maple.durable.graph_runtime import Deployment
from maple.observe.contract import _integer
from tools._production_health import alerts
from tools._production_rollout import campaign, verify
from tools.observe_release_check import _Parser


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = _Parser(
        description=__doc__,
        allow_abbrev=False,
        epilog="Example: python -m tools.production_rollout --plan plan.json prepare",
    )
    parser.add_argument(
        "--plan", type=Path, required=True, help="Private 0600 campaign file"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "prepare", help="Create missing manifests and print campaign pin"
    )
    for action in ("verify", "check", "propose", "approve"):
        cmd = commands.add_parser(action, allow_abbrev=False)
        cmd.add_argument("--pin", required=True, help="Reviewed campaign pin")
        for name in ("key-file", "baseline-file", "candidate-file"):
            cmd.add_argument(
                "--" + name, type=Path, help="Required for answer campaigns"
            )
        if action != "verify":
            cmd.add_argument("--workspace", required=True)
        if action in ("propose", "approve"):
            cmd.add_argument("--revision", type=int, required=True)
    return parser.parse_args(argv)


def _advance(
    args: argparse.Namespace, items: list[Deployment], minimum: int
) -> dict[str, Any]:
    target = [item.workspace for item in items].index(args.workspace)
    if args.command != "check":
        _integer(args.revision)
    # production_status holds shared release locks through the decision. A
    # concurrent pause of a prior stage must serialize with this transaction.
    with Database.from_env()._transaction() as cur:
        for item in items[: target + 1]:
            identity = (item.workspace, item.capability, item.plan.fingerprint)
            cur.execute("SELECT maple_v1.production_status(%s,%s,%s)", identity)
            status = cur.fetchone()[0]
            if alerts(status) or status["ready"] is not True:
                raise ValueError
            if item.workspace != args.workspace:
                if (
                    status["active"] is not True
                    or status["health"]["completed"] < minimum
                ):
                    raise ValueError
                continue
            if args.command != "check":
                if (
                    status["active"] is not False
                    or status["pending"] is not (args.command == "approve")
                    or status["revision"] != args.revision
                    or any(status["health"].values())
                ):
                    raise ValueError
                cur.execute(
                    "SELECT maple_v1.production_control(%s,%s,%s,%s,%s)",
                    (*identity, args.command, str(args.revision)),
                )
                status = cur.fetchone()[0]
            return {
                key: status[key] for key in ("revision", "active", "pending", "workers")
            }
    raise ValueError


def _execute(args: argparse.Namespace) -> dict[str, Any]:
    plan, items, pin = campaign(args.plan, prepare=args.command == "prepare")
    if args.command == "prepare":
        return dict(
            pin=pin,
            capability=items[0].capability,
            applications=plan["applications"],
            stages=[
                dict(workspace=item.workspace, fingerprint=item.plan.fingerprint)
                for item in items
            ],
        )
    if args.pin != pin:
        raise ValueError
    quality = verify(args, plan, items, pin)
    if args.command == "verify":
        return quality
    if not quality["passed"]:
        raise ValueError
    return _advance(args, items, plan["minimum_completed"])


def main(argv: list[str] | None = None) -> int:
    try:
        result = _execute(_arguments(argv))
    except (DurableError, KeyError, OSError, TypeError, ValueError, sqlite3.Error):
        print(
            "Campaign rejected. Check plan, evidence, permissions and release status.",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0 if result.get("passed", True) else 2


if __name__ == "__main__":
    raise SystemExit(main())
