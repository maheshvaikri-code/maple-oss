"""Qualify a dedicated synthetic workspace using independent processes."""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import NoReturn

from maple.durable import Database, DurableClient, DurableError, DurableWorker

_PLAN = [[{"name": "echo", "policy": "pure"}]]
_UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # Never quote untrusted arguments in reports.
        raise ValueError


def _parse() -> argparse.Namespace:
    argv = sys.argv[1:]
    help_only = argv[-1:] in (["-h"], ["--help"])
    parser = _Parser(
        add_help=len(argv) == 1 and help_only,
        prog="python -m tools.site_workflow",
        allow_abbrev=False,
        description=__doc__,
        epilog="See docs/site-workflow.md for examples.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command, help_text in (
        ("submit", "Submit one synthetic echo"),
        ("work", "Poll once for the expected task"),
        ("replay", "Check the result and replay the original submission"),
        ("verify", "Read and check the result without submitting"),
    ):
        sub = commands.add_parser(
            command,
            help=help_text,
            allow_abbrev=False,
            add_help=len(argv) == 2 and help_only,
        )
        sub.add_argument("--exercise", required=True, help="32 lowercase hex digits")
        sub.add_argument("--client", required=True, help="Expected submitter login")
        sub.add_argument("--worker", required=True, help="Expected worker login")
        sub.add_argument("--marker", required=True, help="Synthetic worker agent ID")
        if command == "work":
            sub.add_argument("--task-id", required=True)
        if command in ("verify", "replay"):
            sub.add_argument("--run-id", required=True)
    options = [arg.partition("=")[0] for arg in argv if arg.startswith("--")]
    if len(options) != len(set(options)):
        raise ValueError
    args = parser.parse_args()
    if (
        not re.fullmatch("[0-9a-f]{32}", args.exercise)
        or args.client == args.worker
        or not all(
            re.fullmatch("[a-z_][a-z0-9_]{0,62}", login)
            for login in (args.client, args.worker)
        )
        or not re.fullmatch("[A-Za-z0-9_-]{1,64}", args.marker)
        or any(
            not re.fullmatch(_UUID, value)
            for key, value in vars(args).items()
            if key in ("run_id", "task_id")
        )
    ):
        raise ValueError
    return args


def _work(
    client: DurableClient, args: argparse.Namespace, payload: dict[str, str]
) -> None:
    matched = False

    def echo(body: object, prior: object, key: str) -> object:
        nonlocal matched
        if key != args.task_id or body != payload or prior != {}:
            raise ValueError
        matched = True
        return {"echo": body, "marker": args.marker}

    with DurableWorker(
        client.db, client.workspace, args.marker, "site_echo", "1", {"echo": echo}
    ) as worker:
        if not worker.run_once():
            raise DurableError("NO_WORK")
        # run_once also returns True for a reported handler failure.
        if not matched:
            raise DurableError("TASK_MISMATCH")


def _execute(args: argparse.Namespace) -> dict[str, str]:
    db = Database.from_env()
    if db.user != (args.worker if args.command == "work" else args.client):
        raise DurableError("WRONG_LOGIN")
    client = DurableClient(db, "site_" + args.exercise)
    payload = {
        "exercise": args.exercise,
        "client": args.client,
        "worker": args.worker,
        "marker": args.marker,
    }
    if args.command == "work":
        _work(client, args, payload)
        return {"task_id": args.task_id}

    def submit() -> str:
        receipt = client.submit(args.exercise, "site_echo", "1", payload, _PLAN)
        return str(receipt["run_id"])

    run_id = submit() if args.command == "submit" else args.run_id
    status = client.status(run_id)
    (task,) = status["tasks"]
    if (
        status["run_id"] != run_id
        or status["workspace"] != client.workspace
        or task["run_id"] != run_id
        or status["principal"] != args.client
        or status["workflow"] != "site_echo"
        or status["version"] != "1"
        or task["name"] != "echo"
        or task["policy"] != "pure"
        or not re.fullmatch(_UUID, run_id)
        or not re.fullmatch(_UUID, task["task_id"])
    ):
        raise DurableError("RECEIPT_MISMATCH")
    if args.command != "submit":
        if status["state"] != "succeeded":
            raise DurableError("NOT_COMPLETE")
        history = client.history(run_id)
        if (
            task["agent_id"] != args.marker
            or history[-2]["kind"] != "completed"
            or history[-2]["principal"] != args.worker
            or history[-2]["task_id"] != task["task_id"]
        ):
            raise DurableError("WORKER_MISMATCH")
        if client.result(run_id) != {"echo": {"echo": payload, "marker": args.marker}}:
            raise DurableError("RESULT_MISMATCH")
        if args.command == "replay" and submit() != run_id:
            raise DurableError("RECEIPT_MISMATCH")
    return {"run_id": run_id, "task_id": task["task_id"]}


def main() -> int:
    """Emit one JSON report without database details or payloads."""
    try:
        args = _parse()
    except ValueError:
        print(json.dumps({"error": "INVALID_ARGUMENTS"}), file=sys.stderr)
        return 2
    try:
        print(json.dumps(_execute(args)))
        return 0
    except DurableError as exc:
        code = (
            exc.code
            if exc.code
            in {
                "WRONG_LOGIN",
                "FORBIDDEN",
                "NO_WORK",
                "TASK_MISMATCH",
                "NOT_COMPLETE",
                "WORKER_MISMATCH",
                "RESULT_MISMATCH",
                "RECEIPT_MISMATCH",
                "COMMIT_UNCONFIRMED",
                "DATABASE_UNAVAILABLE",
                "UNSAFE_SOCKET",
                "INVALID_DATABASE_CONFIG",
                "IDEMPOTENCY_CONFLICT",
                "PLAN_MISMATCH",
            }
            else "WORKFLOW_FAILED"
        )
    except Exception:
        # Driver exceptions and malformed authority responses may include secrets.
        code = "WORKFLOW_FAILED"
    print(json.dumps({"error": code}), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
