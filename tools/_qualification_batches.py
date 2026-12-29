"""Compare bounded local acceptance results across fresh interpreters."""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

_BATCHES = 3
_ITERATIONS = 20
_TIMEOUT_SECONDS = 30
_CHECKS = {"delivery", "review", "lifecycle", "quality"}
_BLOCKERS = (
    "deployment",
    "cross-host recovery",
    "independent assessment",
    "representative benchmarks",
    "24-hour soak",
    "release approval",
)


def _project(report: dict[str, Any]) -> dict[str, Any]:
    """Only the worker sees the raw evidence."""
    if (
        report["schema"] != "maple.local.qualification/1"
        or report["passed"] is not True
        or report["release_ready"] is not False
        or report["blockers"] != list(_BLOCKERS)
        or type(report["iterations"]) is not int
        or report["iterations"] != _ITERATIONS
        or type(report["checks"]) is not dict
        or report["checks"].keys() != _CHECKS
    ):
        raise ValueError("incomplete qualification")
    checks = {}
    evidence = {}
    for name, check in report["checks"].items():
        if (
            type(check) is not dict
            or check["status"] != "passed"
            or type(check["completed"]) is not int
            or check["completed"] != _ITERATIONS
            or type(check["evidence"]) is not dict
            or not check["evidence"]
        ):
            raise ValueError("missing qualification evidence")
        evidence[name] = check["evidence"]
        checks[name] = {key: check[key] for key in ("completed", "median_ns", "p95_ns")}
    canonical = json.dumps(
        evidence, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return dict(
        checks=checks, fingerprint=hashlib.sha256(canonical.encode()).hexdigest()
    )


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def _parse(raw: bytes) -> tuple[str, dict[str, Any]]:
    if len(raw) > 4096 or b"[" in raw or raw.count(b"{") != len(_CHECKS) + 2:
        raise ValueError("invalid batch envelope")
    obj = json.loads(raw.decode("ascii"), object_pairs_hook=_unique)
    if (
        type(obj) is not dict
        or obj.keys() != {"checks", "fingerprint"}
        or type(obj["fingerprint"]) is not str
        or not re.fullmatch("[0-9a-f]{64}", obj["fingerprint"])
        or type(obj["checks"]) is not dict
        or obj["checks"].keys() != _CHECKS
    ):
        raise ValueError("invalid batch")
    minimum_ns = 0.0
    for check in obj["checks"].values():
        if type(check) is not dict or check.keys() != {
            "completed",
            "median_ns",
            "p95_ns",
        }:
            raise ValueError("invalid measurement")
        median, p95 = check["median_ns"], check["p95_ns"]
        if (
            type(check["completed"]) is not int
            or check["completed"] != _ITERATIONS
            or type(median) is not float
            or type(p95) is not int
            or not 0 < median <= p95 <= _TIMEOUT_SECONDS * 10**9
            or not (median * 2).is_integer()
        ):
            raise ValueError("invalid timing or coverage")
        # Positions 10–11 sum to twice the median. Positions 12–18 are at
        # least its ceiling, and positions 19–20 are at least the p95.
        minimum_ns += 2 * median + 7 * math.ceil(median) + 2 * p95
    if minimum_ns > _TIMEOUT_SECONDS * 10**9:
        raise ValueError("impossible batch duration")
    return obj["fingerprint"], obj["checks"]


def run() -> dict[str, Any]:
    """Stop at the first invalid batch, retaining only validated aggregates."""
    batches = []
    previous = None
    for _ in range(_BATCHES):
        try:
            result = subprocess.run(
                [sys.executable, "-E", "-m", "tools._qualification_batches"],
                cwd=Path(__file__).resolve().parents[1],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=_TIMEOUT_SECONDS,
            )
            if result.returncode != 0:
                break
            fingerprint, checks = _parse(result.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            break
        if previous is not None and previous != fingerprint:
            break
        previous = fingerprint
        batches.append(checks)
    return dict(
        passed=len(batches) == _BATCHES,
        release_ready=False,
        blockers=[*_BLOCKERS, "operational sign-off"],
        completed_batches=len(batches),
        batches=batches,
    )


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit(2)
    from tools import enterprise_acceptance

    print(
        json.dumps(
            _project(enterprise_acceptance.qualify(_ITERATIONS)), allow_nan=False
        )
    )
