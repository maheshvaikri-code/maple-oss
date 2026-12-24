"""Exercise one synthetic durable request between two provisioned logins."""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import NoReturn

from maple.durable.db import Database, DurableError
from maple.durable.exchange import Exchange, Request

_ID = r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse diagnostics can include untrusted arguments.
        raise ValueError


def _parse() -> argparse.Namespace:
    argv = sys.argv[1:]
    parser = _Parser(
        prog="python -m tools.site_exchange",
        description=__doc__,
        epilog="See docs/site-exchange.md for examples.",
        allow_abbrev=False,
        add_help=len(argv) == 1,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("send", "reply", "verify"):
        sub = commands.add_parser(name, allow_abbrev=False, add_help=len(argv) == 2)
        sub.add_argument("--exercise", required=True, help="32 lowercase hex digits")
        sub.add_argument("--client", required=True, help="Expected sender login")
        sub.add_argument("--worker", required=True, help="Expected recipient login")
        if name != "send":
            sub.add_argument("--request-id", required=True, help="ID returned by send")
    options = [arg.partition("=")[0] for arg in argv if arg.startswith("--")]
    args = parser.parse_args()
    if (
        len(options) != len(set(options))
        or not re.fullmatch("[0-9a-f]{32}", args.exercise)
        or args.client == args.worker
        or not all(
            re.fullmatch("[a-z_][a-z0-9_]{0,62}", login)
            for login in (args.client, args.worker)
        )
        or (args.command != "send" and not re.fullmatch(_ID, args.request_id))
    ):
        raise ValueError
    return args


def _execute(args: argparse.Namespace) -> str:
    db = Database.from_env()
    if db.user != (args.worker if args.command == "reply" else args.client):
        raise DurableError("WRONG_LOGIN")
    mail = Exchange(db, "site_" + args.exercise)
    payload = {"exercise": args.exercise, "client": args.client, "worker": args.worker}
    if args.command == "send":
        rid = mail.submit(args.exercise, args.worker, payload)
        if not re.fullmatch(_ID, rid):
            raise DurableError("REQUEST_MISMATCH")
        return rid

    request_id: str = args.request_id
    answer = {"request_id": request_id, "echo": payload}
    if args.command == "reply":
        if mail.pending() != (Request(request_id, args.client, payload),):
            raise DurableError("REQUEST_MISMATCH")
        mail.reply(request_id, answer)
    else:
        status = mail.status(request_id)
        if status.replied is not True:
            raise DurableError("NOT_COMPLETE")
        if status.result != answer:
            raise DurableError("RESULT_MISMATCH")
    return request_id


def main() -> int:
    """Emit one bounded JSON receipt or diagnostic."""
    try:
        args = _parse()
    except ValueError:
        print(json.dumps({"error": "INVALID_ARGUMENTS"}), file=sys.stderr)
        return 2
    try:
        print(json.dumps({"request_id": _execute(args)}))
        return 0
    except DurableError as exc:
        code = (
            exc.code
            if exc.code
            in {
                "WRONG_LOGIN",
                "FORBIDDEN",
                "NOT_COMPLETE",
                "REQUEST_MISMATCH",
                "RESULT_MISMATCH",
                "COMMIT_UNCONFIRMED",
                "DATABASE_UNAVAILABLE",
                "UNSAFE_SOCKET",
                "INVALID_DATABASE_CONFIG",
                "KEY_CONFLICT",
                "REPLY_CONFLICT",
            }
            else "EXCHANGE_FAILED"
        )
    except Exception:
        # Driver failures can carry credentials or payloads.
        code = "EXCHANGE_FAILED"
    print(json.dumps({"error": code}), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
