# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline tool checks and optional durable recovery exercises."""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
from typing import Any, NoReturn, Sequence

from ..autonomy.tools import Tool
from ..core.result import Result
from ..durable import Database, DurableClient, DurableError
from . import HarnessCall, HarnessReport, inspect_run, run_harness
from .runner import _MAX_COST


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse can echo unknown options and their values.
        raise ValueError("INVALID_ARGUMENT")


def _parse(argv: Sequence[str]) -> argparse.Namespace:
    parser = _Parser(
        prog="maple harness",
        allow_abbrev=False,
        description="Evaluate trusted tools and check recovery. Reports are JSON.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser(
        "run",
        allow_abbrev=False,
        help="Simulate a ticket offline",
        description="Simulate classify and post. Each costs one unit.",
    )
    run.add_argument(
        "--approve", action="store_true", help="Approve the simulated post only"
    )
    run.add_argument(
        "--max-cost", type=int, default=2, help="Nonnegative cost cap (default 2)"
    )
    commands.add_parser("test", help="Check success, refusals and errors offline")
    commands.add_parser(
        "drill", help="Test worker crashes in a private PostgreSQL 17 lab"
    )
    inspect = commands.add_parser(
        "inspect", allow_abbrev=False, help="Read a durable receipt using MAPLE_PG_*"
    )
    inspect.add_argument("--workspace", required=True)
    inspect.add_argument("run_id", help="Canonical UUID from a durable receipt")
    args = parser.parse_args(argv)
    if args.command == "run" and not 0 <= args.max_cost <= _MAX_COST:
        parser.error("invalid budget")
    return args


def _ticket(
    approve: bool, budget: int, *, fail: bool = False, expected: str = "updated"
) -> HarnessReport:
    def post() -> Result[str, dict[str, Any]]:
        if fail:
            return Result.err({"errorType": "SIMULATED_OUTAGE"})
        return Result.ok("updated")

    schema = {"type": "object", "properties": {}}
    tools = [
        Tool(
            "classify", "Route a synthetic ticket", schema, lambda: Result.ok("account")
        ),
        Tool("post", "Simulate one update", schema, post, requires_approval=True),
    ]
    return run_harness(
        [HarnessCall("classify"), HarnessCall("post")],
        tools=tools,
        allowlist={"classify", "post"},
        costs={"classify": 1, "post": 1},
        max_calls=2,
        max_cost=budget,
        timeout_seconds=5,
        expected_tools=["classify", "post"],
        expected_output=expected,
        approve=lambda call: approve and call.name == "post",
    )


def _suite() -> dict[str, Any]:
    scenarios = {
        "approved": (_ticket(True, 2), "passed", 2),
        "withheld": (_ticket(False, 2), "approval_denied", 1),
        "budget": (_ticket(True, 1), "cost_limit", 1),
        "tool_error": (_ticket(True, 2, fail=True), "tool_error", 2),
        "wrong_output": (
            _ticket(True, 2, expected="unexpected"),
            "evaluation_failed",
            2,
        ),
    }
    cases = {}
    for name, (report, reason, attempts) in scenarios.items():
        cases[name] = {
            "matched": report.reason == reason
            and report.passed == (reason == "passed")
            and report.spent == attempts
            and report.attempted_tools == ("classify", "post")[:attempts],
            "expected_reason": reason,
            "report": report.to_dict(),
        }
    return {"passed": all(case["matched"] for case in cases.values()), "cases": cases}


def main(argv: Sequence[str]) -> int:
    """Dispatch explicit harness commands without reporting raw exceptions."""
    try:
        args = _parse(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    except ValueError:
        print(
            json.dumps(
                {"error": "INVALID_ARGUMENT", "hint": "See maple harness --help"}
            ),
            file=sys.stderr,
        )
        return 2
    try:
        if args.command == "inspect":
            output = inspect_run(
                DurableClient(Database.from_env(), args.workspace), args.run_id
            )
        elif args.command == "run":
            output = _ticket(args.approve, args.max_cost).to_dict()
        elif args.command == "test":
            output = _suite()
        else:
            from .drill import run_drill

            output = run_drill()
    except DurableError as exc:
        print(json.dumps({"error": exc.code}), file=sys.stderr)
        return 1
    except (OSError, subprocess.SubprocessError, sqlite3.Error):
        print(json.dumps({"error": "DRILL_FAILED"}), file=sys.stderr)
        return 1
    print(json.dumps(output, allow_nan=False, sort_keys=True))
    return 0 if output.get("passed", True) else 1
