"""Static, tenant-scoped Observe dashboard."""

from __future__ import annotations

from base64 import b64encode
from dataclasses import replace
from hashlib import sha256

import pytest

from maple.observe.analytics import alerts, summarize
from maple.observe.contract import Event
from maple.observe.dashboard import render

CALL = Event(
    "org",
    "server",
    "event-secret",
    "trace-secret",
    1,
    "model",
    "ok",
    "agent",
    duration_ms=24,
    model="engine",
    workflow="flow",
    score_bp=9989,
    prompt_tokens=8,
    completion_tokens=3,
    rate_id="v1",
    input_rate=1,
)


def test_empty_and_partial_windows() -> None:
    report = summarize([])
    page = render(report, alerts(report, max_cost_nusd=1))
    assert "No events" in page and "cost_missing" in page
    assert "$0" not in page
    missing = replace(CALL, prompt_tokens=None, completion_tokens=None, status="error")
    partial = summarize([CALL, missing])
    page = render(partial, [])
    assert "Unknown" in page and "1 / 2" in page
    assert "50.00%" in page and "$0.000000008" in page


def test_untrusted_labels_and_offline_policy() -> None:
    report = summarize([CALL])
    attack = '</style><script>alert("bad")</script>'
    report["tenant"] = attack
    report["by_agent"] = {attack: report["by_agent"]["agent"]}
    page = render(report, [attack])
    assert page.count("&lt;script&gt;") == 3
    for marker in (
        "<script",
        "https:",
        "http:",
        "unsafe-inline",
        "trace-secret",
        "event-secret",
    ):
        assert marker not in page
    css = page.split("<style>")[1].split("</style>")[0]
    digest = b64encode(sha256(css.encode()).digest()).decode()
    assert "default-src 'none'" in page and f"'sha256-{digest}'" in page


def test_budget_and_baseline() -> None:
    report = summarize([CALL])
    baseline = summarize([replace(CALL, duration_ms=13)])
    page = render(report, alerts(report, max_cost_nusd=7), baseline=baseline)
    for value in (
        "MAPLE Observe",
        "org",
        "budget_exceeded",
        "Baseline",
        "13 ms",
        "24 ms",
        "99.89%",
        "engine",
        "flow",
        "11",
        "server",
    ):
        assert value in page
    with pytest.raises(ValueError, match="tenant"):
        render(report, [], baseline=summarize([replace(CALL, tenant="other")]))


def test_ranked_groups_are_bounded() -> None:
    rows = [replace(CALL, agent=f"worker{i:02}") for i in range(25)]
    page = render(summarize(rows + [replace(CALL, agent="worker24")]), [])
    assert page.index("worker24") < page.index("worker00")
    assert "worker23" not in page and "20 of 25" in page
