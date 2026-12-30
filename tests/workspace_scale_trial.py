"""Matched loopback handbook trial. Emit only aggregate measurements."""

from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from time import perf_counter
from typing import Any

from tests.workspace_runtime_lab import NODES
from tests.workspace_scale_lab import Gateways, post, scaled

_CASES = {
    "red": (
        "What is the refund policy?",
        "Returns policy",
        "You can return unused items within 30 days of delivery. "
        "Open your order and select Start a return.",
    ),
    "blue": (
        "How do I reset my password?",
        "Sign-in recovery",
        "Select Forgot password on the sign-in page. "
        "Follow the link in your email to set a new password.",
    ),
}
_ROUNDS = 10


def _sample(gateways: Gateways, tenant: str, index: int) -> float:
    question, source, draft = _CASES[tenant]
    # Deliberate ID collisions across tenants make leaked or misrouted rows visible.
    work = dict(
        threadId=f"thread-{index}", runId=f"run-{index}", question=question, document=""
    )
    side = (index + int(tenant == "blue")) % 2
    writer, reader = gateways[side], gateways[1 - side]
    start = perf_counter()
    reply = post(writer, tenant, "/work", work)
    elapsed = (perf_counter() - start) * 1000
    saved = post(reader, tenant, "/state", {})
    replay = post(reader, tenant, "/work", work)
    count = post(reader, tenant, "/api/snapshot", {})["summary"]["count"]
    items = saved["items"]
    if (
        len(items) != index + 1
        or count != len(items)
        or any(
            state["tenant"] != tenant
            or state["items"] != items
            or state["runtime"]["pending"] is not None
            for state in (reply, saved, replay)
        )
    ):
        raise RuntimeError("Saved state or replay mismatch")
    item = items[0]
    if (
        item["runId"] != work["runId"]
        or item["threadId"] != work["threadId"]
        or item["revision"] != 1
        or item["status"] != "draft"
        or any(
            (row["question"], row["source"], row["draft"]) != (question, source, draft)
            for row in items
        )
        or tuple(step["agent"] for step in item["steps"]) != NODES
        or not all(step["passed"] is True for step in item["steps"])
    ):
        raise RuntimeError("Incorrect handbook outcome")
    return elapsed


def measure(gateways: Gateways, rounds: int) -> dict[str, Any]:
    """Run concurrent pairs, keeping verification out of the work timings."""
    samples = []
    failures = 0
    with ThreadPoolExecutor(2) as pool:
        for index in range(rounds):
            pair = [pool.submit(_sample, gateways, tenant, index) for tenant in _CASES]
            for result in pair:
                try:
                    samples.append(result.result())
                except (
                    OSError,
                    HTTPException,
                    RuntimeError,
                    ValueError,
                    KeyError,
                    TypeError,
                    IndexError,
                ):
                    failures += 1
    samples.sort()

    def percentile(p: int) -> float | None:
        return (
            round(samples[math.ceil(len(samples) * p / 100) - 1], 2)
            if samples
            else None
        )

    return dict(
        completed=len(samples),
        failures=failures,
        p50Ms=percentile(50),
        p95Ms=percentile(95),
        p99Ms=percentile(99),
    )


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    results = []
    for replicas in (1, 2):
        with scaled(replicas) as gateways:
            results.append(dict(replicas=replicas, **measure(gateways, _ROUNDS)))
    print(json.dumps(dict(scope="synthetic-loopback", rounds=_ROUNDS, results=results)))
    if any(row["failures"] for row in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
