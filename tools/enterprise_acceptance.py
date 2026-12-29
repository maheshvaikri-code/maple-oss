"""Bounded, offline enterprise acceptance. Never a deployment approval."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from typing import Any, Callable, Mapping
from unittest.mock import Mock

from maple.durable import DurableError
from tests._studio_submissions import Submissions
from tools import _enterprise_delivery as delivery
from tools import _enterprise_lifecycle as lifecycle
from tools import _enterprise_quality as quality
from tools._studio_directory import Conflict
from tools._studio_review import prepare_review


def _review() -> dict[str, object]:
    """Exercise role decisions with fixture identities. Browser login is separate."""
    author, reviewer = Mock(role="author"), Mock(role="reviewer")
    for source in (author, reviewer):
        source._operator.user = source.role
        source._tenant, source._workspace = "lab", "pilot"
        source._changes.return_value.current.return_value = (1, (), ())
    text = delivery.migrate(
        dict(version=1, nodes=["verify", "accept"], edges=[["verify", "accept"]])
    ).to_json()
    draft = dict(op="prepare", text=text, version="v1")
    digest = prepare_review(draft, "lab", "pilot", 1)["sha256"]
    key = secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) if os.name == "posix" else None
        session = Submissions("lab", "pilot", key, receipts=root)
        session.request(author, dict(draft, op="submit", sha256=digest))
        decision = dict(op="approve", key=key, sha256=digest)
        try:
            session.request(author, decision)
        except DurableError:
            pass
        else:
            raise RuntimeError("self-approval accepted")
        session.request(reviewer, decision)
        (item,) = session.request(author, {})["items"]
        if item["execution"] != "completed" or item["nodes"] != ["verify", "accept"]:
            raise RuntimeError("unexpected workflow outcome")
        try:
            session.request(reviewer, decision)
        except Conflict:
            pass
        else:
            raise RuntimeError("duplicate decision accepted")
        if root is not None:
            (receipt,) = root.iterdir()
            evidence = json.loads(receipt.read_bytes())
            if evidence["sha256"] != digest or evidence["action"] != "approve":
                raise RuntimeError("receipt mismatch")
        fresh = Submissions("lab", "pilot", secrets.token_urlsafe(32), receipts=root)
        if fresh.request(author, {})["items"]:
            raise RuntimeError("session state survived")
        return dict(
            completed=1, refused=2, archive="verified" if root else "unavailable"
        )


_CHECKS: dict[str, Callable[[], Mapping[str, object]]] = {
    "delivery": delivery.exercise,
    "review": _review,
    "lifecycle": lifecycle.exercise,
    "quality": quality.exercise,
}

_COUNTS = {
    "delivery": dict(connectors=3, nodes=3),
    "review": dict(completed=1, refused=2),
    "lifecycle": dict(canary_runs=2, restored_runs=10, completed_runs=11),
    "quality": dict(
        baseline_passed=4,
        candidate_passed=4,
        replayed=4,
        fallback_calls=1,
        simulated_nusd=60,
    ),
}


def _snapshot(name: str, result: object) -> dict[str, object]:
    """Detach before validation so a reused dictionary cannot mask drift."""
    if type(result) is not dict or not result:
        raise ValueError("invalid fixture result")
    data = result.copy()
    if any(
        type(key) is not str or (type(value) is not str and type(value) is not int)
        for key, value in data.items()
    ):
        raise ValueError("invalid fixture field")
    # Extra instrumentation may exercise the failure path but cannot publish.
    if name not in _COUNTS:
        return data
    counts = data.copy()
    if name == "delivery":
        mode = counts.pop("installation", None)
        digest = counts.pop("manifest_sha256", None)
        if (
            mode not in ("source-only", "metadata-matched")
            or type(digest) is not str
            or not re.fullmatch("[a-f0-9]{64}", digest)
        ):
            raise ValueError("invalid delivery evidence")
    elif name == "review":
        archive = "verified" if os.name == "posix" else "unavailable"
        if counts.pop("archive", None) != archive:
            raise ValueError("invalid archive evidence")
    if counts != _COUNTS[name]:
        raise ValueError("unexpected fixture counts")
    return data


def qualify(iterations: object) -> dict[str, Any]:
    if type(iterations) is not int or not 1 <= iterations <= 100:
        raise ValueError("expected 1 to 100 iterations")
    checks: dict[str, Any] = {}
    report = dict(
        schema="maple.local.qualification/1",
        iterations=iterations,
        checks=checks,
        passed=False,
        release_ready=False,
        blockers=[
            "deployment",
            "cross-host recovery",
            "independent assessment",
            "representative benchmarks",
            "24-hour soak",
            "release approval",
        ],
    )
    for name, exercise in _CHECKS.items():
        times: list[int] = []
        evidence = None
        for _ in range(iterations):
            start = perf_counter_ns()
            try:
                outcome = _snapshot(name, exercise())
                if evidence is not None and evidence != outcome:
                    raise RuntimeError("inconsistent evidence")
            except Exception:
                checks[name] = dict(completed=len(times), status="failed")
                return report
            times.append(perf_counter_ns() - start)
            evidence = outcome
        if name not in _COUNTS:
            checks[name] = dict(completed=len(times), status="failed")
            return report
        times.sort()
        checks[name] = dict(
            completed=len(times),
            status="passed",
            evidence=evidence,
            median_ns=median(times),
            p95_ns=times[(95 * len(times) - 1) // 100],
            iterations_per_second=round(len(times) * 1e9 / max(sum(times), 1), 2),
        )
    report["passed"] = checks.keys() == _COUNTS.keys()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--iterations", type=int, default=1, choices=range(1, 101), metavar="1..100"
    )
    result = qualify(parser.parse_args().iterations)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
