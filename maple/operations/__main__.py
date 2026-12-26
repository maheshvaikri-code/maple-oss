# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Inspect a closed, trusted operations JSONL snapshot locally."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .report import render, report
from .telemetry import validate_event


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate field")
    return row


def _read(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open("rb") as stream:
        while True:
            line = stream.readline(1025)
            if not line:
                return rows
            if len(line) > 1024 or not line.endswith(b"\n") or len(rows) >= 10000:
                raise ValueError("invalid snapshot")
            rows.append(
                validate_event(
                    json.loads(line.decode("utf-8"), object_pairs_hook=_unique)
                )
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--target", type=float, default=0.99)
    parser.add_argument("--request-id")
    parser.add_argument("--format", choices=("html", "json", "check"), default="json")
    args = parser.parse_args()
    try:
        rows = _read(args.snapshot)
        if args.format == "html":
            print(render(rows, args.target, args.request_id))
            return 0
        summary = report(rows, args.target, args.request_id)
    except (OSError, ValueError, RecursionError):
        print(
            "Unable to read a complete operations snapshot or invalid options.",
            file=sys.stderr,
        )
        return 2
    if args.format == "check":
        components = summary["components"]
        print(json.dumps(components, sort_keys=True))
        if not components:
            return 2
        return int(any(row["budget_remaining"] < 0 for row in components.values()))
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
