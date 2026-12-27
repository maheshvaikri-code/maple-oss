"""Local, operator-only governance console for a dedicated tenant authority."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from time import sleep

from maple.durable import Database, DurableError
from maple.security._authority import PolicyAuthority
from maple.security._policy_changes import PolicyChanges
from maple.security._policy_watch import Snapshot, compare, dashboard, load, offboard

_ACTIONS = {
    "snapshot": "Print the current sensitive policy for editing",
    "diff": "Compare a proposed JSON document with the current policy",
    "propose": "Submit a replacement against its base version",
    "offboard": "Propose removal of every grant for a subject",
    "inspect": "Review a proposal and its confirmation value",
    "approve": "Publish the exact proposal after independent inspection",
    "reject": "Close the inspected proposal without publication",
    "dashboard": "Check retained node counts and drift against a trusted file",
}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Example: python -m tools.governance_console --tenant one snapshot",
    )
    parser.add_argument("--tenant", required=True, help="Configured tenant identifier")
    parser.add_argument("--json", action="store_true", help="Compact JSON per result")
    commands = parser.add_subparsers(dest="action", required=True)
    for action, help_text in _ACTIONS.items():
        sub = commands.add_parser(action, help=help_text, description=help_text)
        if action in ("propose", "diff", "dashboard"):
            sub.add_argument("file", type=Path, help="Private JSON snapshot")
        if action == "dashboard":
            sub.add_argument(
                "--samples",
                type=int,
                default=1,
                help="1 to 3600 checks, one second apart",
            )
        if action == "offboard":
            sub.add_argument("subject", help="Exact canonical subject")
        if action in ("inspect", "approve", "reject"):
            sub.add_argument("change", help="Proposal ID returned to the author")
        if action in ("approve", "reject"):
            sub.add_argument(
                "--confirm", required=True, help="Confirmation from inspect"
            )
    return parser


def _run(args: argparse.Namespace, changes: PolicyChanges) -> dict[str, object]:
    current = Snapshot(args.tenant, *changes.current())
    if args.action == "snapshot":
        return asdict(current)
    if args.action in ("diff", "propose", "offboard"):
        draft = (
            offboard(current, args.subject)
            if args.action == "offboard"
            else load(args.file)
        )
        delta = compare(current, draft)
        if args.action == "diff":
            return delta
        if draft.version != current.version or draft == current:
            raise ValueError
        return {
            "change": changes.propose(
                expected_version=draft.version, grants=draft.grants, rules=draft.rules
            )
        }
    author, base, grants, rules, status = changes.inspect(args.change)
    proposal = Snapshot(args.tenant, base, grants, rules)
    review = {"change": args.change, "author": author, "proposal": asdict(proposal)}
    confirmation = hashlib.sha256(
        json.dumps(review, sort_keys=True).encode()
    ).hexdigest()
    if args.action == "inspect":
        return {
            **review,
            "status": status,
            "confirmation": confirmation,
            "current_version": current.version,
            "diff": compare(current, proposal) if current.version == base else None,
        }
    if status != "pending" or args.confirm != confirmation:
        raise ValueError
    approve = args.action == "approve"
    changes.decide(args.change, approve=approve)
    return {"change": args.change, "status": "approved" if approve else "rejected"}


def main(argv: list[str] | None = None) -> int:
    """Exit 3 on drift, 2 on usage error and 1 on operational failure."""
    parser = _parser()
    args = parser.parse_args(argv)
    if args.action == "dashboard" and not 1 <= args.samples <= 3600:
        parser.error("samples must be between 1 and 3600")

    def show(data: dict[str, object]) -> None:
        print(
            json.dumps(data, indent=None if args.json else 2, sort_keys=True),
            flush=True,
        )

    try:
        db = Database.from_env()
        if args.action == "dashboard":
            authority = PolicyAuthority(db, tenant=args.tenant)
            baseline = load(args.file)
            for index in range(args.samples):
                if index:
                    sleep(1)
                report = dashboard(authority, baseline)
                show(report)
                if report["drift"]:
                    return 3
        else:
            show(_run(args, PolicyChanges(db, tenant=args.tenant)))
        return 0
    except (OSError, ValueError, DurableError):
        print(
            "Operation failed. Verify the login, input and current policy. "
            "Check proposal status before retrying a write.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
