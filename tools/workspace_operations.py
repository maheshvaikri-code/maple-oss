"""Inspect a disposable lab or close a terminal reservation without retrying."""

import argparse
import getpass
import json
import sys
import warnings

from maple.durable import Database, DurableError
from tools._workspace_operations import operate
from tools._workspace_runtime import DATABASE
from tools._workspace_state import Conflict


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--socket", required=True)
    parser.add_argument("--tenant", choices=("red", "blue"), required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    inspect = commands.add_parser("inspect", allow_abbrev=False)
    inspect.add_argument("incident")
    inspect.add_argument(
        "--mermaid", action="store_true", help="Show task states as a Mermaid graph"
    )
    close = commands.add_parser(
        "close",
        allow_abbrev=False,
        help="Close only the Workspace reservation. Durable evidence stays unchanged.",
    )
    close.add_argument("incident")
    close.add_argument("--revision", type=int, required=True)
    args = parser.parse_args()
    try:
        db = Database("owner", DATABASE, unix_sock=args.socket)
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            key = (
                getpass.getpass("Lab operator key: ")
                if sys.stdin.isatty()
                else sys.stdin.readline(100).rstrip("\r\n")
            )
        report = operate(
            db,
            args.tenant,
            key,
            getattr(args, "incident", None),
            close_revision=getattr(args, "revision", None),
        )
    except (
        Conflict,
        PermissionError,
        ValueError,
        OSError,
        DurableError,
        EOFError,
        getpass.GetPassWarning,
    ):
        raise SystemExit(
            "Operation unconfirmed. Check the lab, authority and incident."
        ) from None
    if getattr(args, "mermaid", False):
        # Labels come only from pinned stage names and constrained task states.
        print("flowchart LR")
        for index, task in enumerate(report["stages"]):
            label = f"{task['stage']} · {task['state']} · attempt {task['attempt']}"
            print(f'    s{index}["{label}"]')
            if index:
                print(f"    s{index-1} --> s{index}")
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
