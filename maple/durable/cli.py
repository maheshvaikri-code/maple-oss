# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""JSON command line for durable workflows and the synthetic echo worker."""

from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from contextlib import ExitStack
from types import FrameType
from typing import TYPE_CHECKING, NoReturn, Sequence

if TYPE_CHECKING:
    from .db import Database

_MUTATIONS = ("approve", "revoke", "cancel", "resolve")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse may quote the payload or an unknown credential flag.
        hint = (
            message
            if message.startswith("the following arguments are required:")
            else "Check command arguments"
        )
        raise ValueError(f"{hint}. See {self.prog} --help.")


def _parse(argv: Sequence[str]) -> argparse.Namespace:
    parser = _Parser(
        prog="maple durable",
        description="JSON output. Requires Python 3.11+ and the durable extra.",
        epilog="Example: maple durable --workspace demo discover echo@1",
        allow_abbrev=False,
    )
    parser.add_argument("--workspace", help="Required except for install and check")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(
        name: str, help_text: str, example: str = ""
    ) -> argparse.ArgumentParser:
        prefix = "" if name in ("install", "check") else "--workspace demo "
        return commands.add_parser(
            name,
            description=help_text,
            help=help_text,
            allow_abbrev=False,
            epilog=f"Example: maple durable {prefix}{name} {example}",
        )

    command("install", "Install the schema as the migrator")
    command("check", "Check the installed runtime version")
    command("stats", "Show workspace queue and recovery gauges (operator only)")
    grant = command(
        "grant", "Preview a workspace grant", "alice worker --capability echo@1"
    )
    grant.add_argument("principal")
    grant.add_argument("role", choices=("worker", "operator", "approver", "submitter"))
    grant.add_argument("--capability", default="")
    grant.add_argument("--apply", action="store_true", help="Apply the grant")
    define = command(
        "define",
        "Preview an immutable workflow definition",
        """echo 1 --steps '[[{"name":"echo","policy":"pure"}]]'""",
    )
    define.add_argument("workflow")
    define.add_argument("version")
    define.add_argument("--steps", required=True, metavar="JSON")
    define.add_argument("--apply", action="store_true", help="Pin the workflow")
    command("discover", "List live workers by capability", "echo@1").add_argument(
        "capability"
    )
    submit = command(
        "submit", "Submit a synthetic echo@1 run", "--key k --payload '{}'"
    )
    submit.add_argument("--key", required=True)
    submit.add_argument("--payload", required=True, metavar="JSON")
    submit.add_argument(
        "--approval",
        action="store_true",
        help="Match a deployed echo step that requires approval",
    )
    worker = command(
        "worker", "Run echo@1 until SIGINT or SIGTERM drains it", "--agent-id a"
    )
    worker.add_argument("--agent-id", required=True)
    worker.add_argument("--once", action="store_true", help="Poll once and exit")
    for name in ("status", "result", "history", "inspect"):
        description = (
            "Show status and history" if name == "inspect" else f"Show run {name}"
        )
        command(name, description, "RUN_ID").add_argument("run_id")
    for name in _MUTATIONS:
        example = "RUN_ID --revision 2 --reason reviewed"
        if name == "resolve":
            example += " --output '{}'"
        action = command(name, f"Preview {name} for a run", example)
        action.add_argument("run_id")
        action.add_argument("--revision", type=int, required=True)
        action.add_argument("--reason", required=True)
        action.add_argument(
            "--apply", action="store_true", help="Apply the proposed action"
        )
        if name == "resolve":
            action.add_argument("--output", required=True, metavar="JSON")

    args = parser.parse_args(argv)
    if args.command not in ("install", "check") and not (args.workspace or "").strip():
        raise ValueError("Provide --workspace NAME before the command.")
    if args.command == "grant" and (args.role == "worker") != bool(
        args.capability.strip()
    ):
        raise ValueError("Provide --capability for the worker role only.")
    if args.command in _MUTATIONS and (args.revision < 0 or not args.reason.strip()):
        raise ValueError("Provide a non-negative revision and a reason.")
    if args.command == "define":
        args.steps = _json_value(args.steps)
        if not isinstance(args.steps, list) or not args.steps:
            raise ValueError("Provide a non-empty array of step groups.")
    if args.command == "submit":
        args.payload = _json_value(args.payload)
    if args.command == "resolve":
        args.output = _json_value(args.output)
    return args


def _json_value(raw: str) -> object:
    if len(raw.encode("utf-8", errors="replace")) > 65536:
        raise ValueError("JSON exceeds 64 KiB.")
    try:
        value = json.loads(raw)
        json.dumps(value, allow_nan=False)
        return value
    except (ValueError, RecursionError) as exc:
        raise ValueError("Provide valid, finite JSON with less nesting.") from exc


def _echo(payload: object, prior: object, effect_key: str) -> object:
    return payload


def _worker(db: Database, args: argparse.Namespace) -> dict[str, int]:
    from .worker import DurableWorker

    draining = False

    def drain(signum: int, frame: FrameType | None) -> None:
        nonlocal draining
        draining = True

    processed = 0
    with ExitStack() as stack:
        for sig in (signal.SIGINT, signal.SIGTERM):
            stack.callback(signal.signal, sig, signal.signal(sig, drain))
        with DurableWorker(
            db, args.workspace, args.agent_id, "echo", "1", {"echo": _echo}
        ) as worker:
            while not draining:
                claimed = worker.run_once()
                if claimed:
                    processed += 1
                if args.once or draining:
                    break
                if not claimed:
                    time.sleep(0.25)
    return {"processed": processed}


def _execute(db: Database, args: argparse.Namespace) -> object:
    command = args.command
    if command == "install":
        db.install()
        return {"installed": True}
    if command == "check":
        return db.call("check_runtime")
    if command == "define":
        db.define(args.workspace, args.workflow, args.version, args.steps)
        return {"applied": True}
    if command == "grant":
        db.grant(args.principal, args.workspace, args.role, args.capability)
        return {"applied": True}
    if command == "worker":
        return _worker(db, args)
    if command == "discover":
        from .registry import Registry

        return Registry(db, args.workspace).discover(args.capability)

    from .client import DurableClient

    client = DurableClient(db, args.workspace)
    if command == "stats":
        return client.get_statistics()
    if command == "submit":
        step: dict[str, object] = {"name": "echo", "policy": "pure"}
        if args.approval:
            step["approval"] = True
        return client.submit(args.key, "echo", "1", args.payload, [[step]])
    run_id = args.run_id
    if command == "inspect":
        return {"status": client.status(run_id), "history": client.history(run_id)}
    if command == "resolve":
        return client.resolve(run_id, args.revision, args.reason, args.output)
    if command in _MUTATIONS:
        action = {
            "approve": client.approve,
            "cancel": client.cancel,
            "revoke": client.revoke,
        }
        return action[command](run_id, args.revision, args.reason)
    read = {"status": client.status, "result": client.result, "history": client.history}
    return read[command](run_id)


def main(argv: Sequence[str]) -> int:
    """Return 0 on success, 1 on a durable error or 2 for invalid arguments."""
    try:
        args = _parse(argv)
    except SystemExit as exc:  # argparse --help
        return int(exc.code or 0)
    except ValueError as exc:
        print(
            json.dumps({"error": "INVALID_ARGUMENT", "hint": str(exc)}), file=sys.stderr
        )
        return 2
    if getattr(args, "apply", None) is False:
        print(json.dumps({"applied": False, "proposal": vars(args)}, sort_keys=True))
        return 0

    from .db import Database, DurableError

    try:
        output = _execute(Database.from_env(), args)
    except DurableError as exc:
        print(json.dumps({"error": exc.code}), file=sys.stderr)
        return 1
    print(json.dumps(output, sort_keys=True, allow_nan=False))
    return 0
