"""Check Python scanner coverage without publishing raw reports."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError
    return data


def require(ok: bool) -> None:
    if not ok:
        raise ValueError


def audit(report: dict[str, Any]) -> None:
    expected = set()
    for line in Path("third-party.txt").read_text(encoding="utf-8").splitlines():
        name, version = line.split("==")
        require(bool(name and version))
        expected.add((re.sub("[-_.]+", "-", name.lower()), version))
    deps = report["dependencies"]
    require(isinstance(deps, list) and 0 < len(deps) == len(expected))
    for dep in deps:
        require(dep["vulns"] == [] and "skip_reason" not in dep)
        expected.remove((dep["name"], dep["version"]))
    print(f"Python audit covered {len(deps)} packages.")


def bandit(report: dict[str, Any], status: str) -> None:
    metrics = report["metrics"]
    files = {p.as_posix() for p in Path("maple").rglob("*.py")}
    require(bool(files) and set(metrics) == files | {"_totals"})
    results = report["results"]
    require(isinstance(results, list) and report["errors"] == [])
    require(status == ("1" if results else "0"))
    counts: Counter[str] = Counter()
    for finding in results:
        require(finding["issue_severity"] == "LOW" and finding["filename"] in files)
        counts[finding["filename"]] += 1
    counts["_totals"] = len(results)
    for filename, row in metrics.items():
        require(isinstance(row, dict))
        for level in ("LOW", "MEDIUM", "HIGH", "UNDEFINED"):
            count = row[f"SEVERITY.{level}"]
            require(
                type(count) is int
                and count == (counts[filename] if level == "LOW" else 0)
            )
    print(f"Bandit covered {len(files)} files with {len(results)} low findings.")


def main(args: list[str]) -> int:
    try:
        if args == ["audit"]:
            audit(
                json.loads(
                    Path("audit-report.json").read_bytes(), object_pairs_hook=unique
                )
            )
        elif len(args) == 2 and args[0] == "bandit":
            bandit(
                json.loads(
                    Path("bandit-report.json").read_bytes(), object_pairs_hook=unique
                ),
                args[1],
            )
        else:
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        print(
            "Python scanner failed or evidence was incomplete. Review locally.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
