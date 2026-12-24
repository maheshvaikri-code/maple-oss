# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Read-only recovery evidence for a fenced workspace. See ADR-177."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import NoReturn, Sequence

from ._inventory import CATEGORIES, inventory, validate_workspace
from .db import Database, DurableError

__all__ = ["capture", "compare"]

_MAX_BYTES = 16384
_SHA256 = re.compile("[0-9a-f]{64}")


def _encode(workspace: str, rows: dict[str, tuple[int, str]]) -> bytes:
    categories = {}
    for name in CATEGORIES:
        count, digest = rows[name]
        if (
            type(count) is not int
            or not 0 <= count < 2**63
            or not isinstance(digest, str)
            or not _SHA256.fullmatch(digest)
        ):
            raise DurableError("INVALID_EVIDENCE")
        categories[name] = {"count": count, "sha256": digest}
    document = {"version": 1, "workspace": workspace, "categories": categories}
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode() + b"\n"


def capture(db: Database, workspace: str) -> bytes:
    """Return a deterministic v1 JSON manifest. Pin its exact bytes separately."""
    return _encode(workspace, inventory(db, workspace))


def _verify(
    workspace: str, reference: bytes, expected_sha256: str
) -> dict[str, tuple[int, str]]:
    validate_workspace(workspace)
    if (
        type(reference) is not bytes
        or len(reference) > _MAX_BYTES
        or not isinstance(expected_sha256, str)
        or hashlib.sha256(reference).hexdigest() != expected_sha256
    ):
        raise DurableError("UNTRUSTED_EVIDENCE")
    try:
        categories = json.loads(reference.decode("utf-8"))["categories"]
        rows = {
            name: (categories[name]["count"], categories[name]["sha256"])
            for name in CATEGORIES
        }
    except (ValueError, TypeError, KeyError, RecursionError):
        raise DurableError("INVALID_EVIDENCE") from None
    # Reconstruct only the supported fields. Exact bytes also reject duplicate
    # keys, version coercion, unknown fields and different workspaces.
    if _encode(workspace, rows) != reference:
        raise DurableError("INVALID_EVIDENCE")
    return rows


def compare(
    db: Database, workspace: str, reference: bytes, *, expected_sha256: str
) -> tuple[str, ...]:
    """Return sorted differing categories, or raise DurableError for invalid evidence.

    Supply the lowercase SHA-256 recorded independently at the trusted cutover.
    Equality alone does not authorize resuming workers.
    """
    expected = _verify(workspace, reference, expected_sha256)
    actual = inventory(db, workspace)
    return tuple(sorted(name for name in CATEGORIES if expected[name] != actual[name]))


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # Argparse diagnostics can contain user-supplied arguments.
        raise DurableError("INVALID_ARGUMENTS")


def main(argv: Sequence[str] | None = None) -> int:
    """Exit 0 for capture or equality, 1 for differences, 2 for errors."""
    # A help action exits successfully even when mixed with invalid arguments.
    # Enable it only for standalone help so checks cannot silently be skipped.
    argv = list(sys.argv[1:] if argv is None else argv)
    help_only = argv[-1:] in (["-h"], ["--help"])
    sub_help = len(argv) == 2 and help_only
    parser = _Parser(
        add_help=len(argv) == 1 and help_only,
        prog="python -m maple.durable.evidence",
        description="Compare snapshots. A match alone cannot authorize recovery.",
        epilog="Example: capture demo > demo.json",
        allow_abbrev=False,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser(
        "capture",
        add_help=sub_help,
        help="Write a manifest to stdout",
        epilog="Example: capture demo > demo.json",
    )
    export.add_argument("workspace")
    check = commands.add_parser(
        "compare",
        add_help=sub_help,
        help="List differing categories",
        allow_abbrev=False,
        epilog="Example: compare demo demo.json --sha256 HEX",
    )
    check.add_argument("workspace")
    check.add_argument("file", type=Path)
    check.add_argument(
        "--sha256", required=True, help="Independently trusted lowercase SHA-256"
    )
    try:
        args = parser.parse_args(argv)
        db = Database.from_env()
        if args.command == "capture":
            sys.stdout.buffer.write(capture(db, args.workspace))
            sys.stdout.buffer.flush()
            return 0
        with args.file.open("rb") as stream:
            reference = stream.read(_MAX_BYTES + 1)
        changed = compare(db, args.workspace, reference, expected_sha256=args.sha256)
        print(json.dumps({"matched": not changed, "changed": changed}), flush=True)
        return int(bool(changed))
    except Exception:
        # Database errors can contain arbitrary server-provided details.
        print(
            "Check arguments, reference, pin and database access. See --help.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
