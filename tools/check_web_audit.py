"""Require a successful npm audit and complete, clean v2 evidence."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

NPM = "npm.cmd" if sys.platform == "win32" else "npm"
ROOT = Path(__file__).resolve().parents[1]
MAX_REPORT_BYTES = 1024 * 1024
TIMEOUT_SECONDS = 120
SEVERITIES = {"info", "low", "moderate", "high", "critical", "total"}
DEPENDENCIES = {"prod", "dev", "optional", "peer", "peerOptional", "total"}


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def _clean(data: bytes, expected: int) -> bool:
    if len(data) > MAX_REPORT_BYTES:
        return False
    report = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object)
    if not isinstance(report, dict) or report.keys() != {
        "auditReportVersion",
        "vulnerabilities",
        "metadata",
    }:
        return False
    version = report["auditReportVersion"]
    if type(version) is not int or version != 2 or report["vulnerabilities"] != {}:
        return False
    metadata = report["metadata"]
    if not isinstance(metadata, dict) or metadata.keys() != {
        "vulnerabilities",
        "dependencies",
    }:
        return False
    counts = metadata["vulnerabilities"]
    deps = metadata["dependencies"]
    # npm counts the root in prod but excludes it from total. Dev and
    # optional can overlap, so adding categories would reject valid reports.
    return (
        isinstance(counts, dict)
        and counts.keys() == SEVERITIES
        and all(type(n) is int and n == 0 for n in counts.values())
        and isinstance(deps, dict)
        and deps.keys() == DEPENDENCIES
        and all(type(n) is int and n >= 0 for n in deps.values())
        and deps["total"] == expected
        and 0 < deps["dev"] <= deps["total"]
        and 1 <= deps["prod"] <= deps["total"] + 1 - deps["dev"]
        and deps["total"] + 1 <= sum(v for k, v in deps.items() if k != "total")
        and all(deps[k] <= deps["total"] for k in ("optional", "peer", "peerOptional"))
    )


def main() -> int:
    """Run from the repository root. Never echo scanner diagnostics."""
    try:
        web = ROOT / "apps" / "maple-web"
        for path in (ROOT / ".npmrc", web / ".npmrc", web / "npm-shrinkwrap.json"):
            try:
                path.lstat()
            except FileNotFoundError:
                continue
            print("Unexpected npm configuration or alternate lock.", file=sys.stderr)
            return 1
        lock = json.loads(
            (web / "package-lock.json").read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
        )
        packages = lock.get("packages") if isinstance(lock, dict) else None
        if not isinstance(packages, dict) or "" not in packages or len(packages) < 2:
            print("Missing Web lock coverage.", file=sys.stderr)
            return 1
        with tempfile.TemporaryFile() as output:
            result = subprocess.run(
                [NPM, "audit", "--json", "--include=dev", "--ignore-scripts"],
                cwd=web,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.DEVNULL,
                timeout=TIMEOUT_SECONDS,
                check=False,
            )
            output.seek(0)
            clean = result.returncode == 0 and _clean(
                output.read(MAX_REPORT_BYTES + 1), len(packages) - 1
            )
    except (OSError, subprocess.TimeoutExpired):
        print("Web audit unavailable or timed out.", file=sys.stderr)
        return 1
    except (ValueError, RecursionError):
        clean = False
    if not clean:
        print("Web audit failed. Check findings and scanner evidence.", file=sys.stderr)
        return 1
    print("Web audit passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
