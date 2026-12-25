"""Integration checks for opt-in Core projections."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

import pytest

from maple.autonomy.evaluation import EvalResult
from maple.autonomy.events import EventStream
from maple.autonomy.workflow import WorkflowRun
from maple.observe.adapters import AgentObserver, eval_event, workflow_event
from maple.observe.contract import RateCard
from maple.observe.ledger import Ledger

META: Dict[str, Any] = dict(
    tenant="org",
    producer="worker",
    event_id="case",
    trace_id="run",
    timestamp_ms=10,
    agent="a",
)


@pytest.fixture
def ledger(tmp_path: Path) -> Ledger:
    if os.name != "posix":
        pytest.skip("Ledger requires POSIX private storage")
    tmp_path.chmod(0o700)
    return Ledger(tmp_path / "ledger", "org")


@pytest.mark.parametrize(
    "usage",
    [
        {"prompt_tokens": -1},
        {"prompt_tokens": False, "completion_tokens": 1},
        {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 11},
        {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": -1},
        "private",
    ],
)
def test_rejected_usage_atomic(ledger: Ledger, usage: Any) -> None:
    stream = EventStream()
    observer = AgentObserver(ledger, "worker", model="m")
    stream.subscribe(observer).unwrap()
    stream.publish(
        "run.failed", {"agent_id": "a", "usage": usage}, run_id="run"
    ).unwrap()
    assert observer.failures == 1
    assert ledger.read() == []


@pytest.mark.parametrize(
    "usage",
    [
        {},
        {"prompt_tokens": 2},
        {"prompt_tokens": 0, "completion_tokens": 2},
        {"prompt_tokens": 0, "completion_tokens": 0},
    ],
)
def test_incomplete_usage_unknown(ledger: Ledger, usage: Dict[str, int]) -> None:
    stream = EventStream()
    observer = AgentObserver(
        ledger, "worker", model="m", rates=RateCard("v1", 1, 1, 0, 0)
    )
    stream.subscribe(observer).unwrap()
    stream.publish(
        "run.cancelled", {"agent_id": "a", "usage": usage}, run_id="run"
    ).unwrap()
    events = ledger.read()
    assert len(events) == 2 and all(e.status == "cancelled" for e in events)
    assert all(e.prompt_tokens is None and e.cost_nusd is None for e in events)


def test_core_subscription_replay_and_privacy(ledger: Ledger) -> None:
    stream = EventStream()
    observer = AgentObserver(
        ledger, "worker", model="m", rates=RateCard("v1", 2, 3, 1, 4)
    )
    stream.subscribe(observer).unwrap()
    payload = {
        "agent_id": "a",
        "usage": {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7},
        "error": "private",
    }
    for kind in ("model.chunk", "model.retry", "tool.completed", "run.completed"):
        stream.publish(
            kind,
            dict(payload, tool="private", arguments="private", is_error=True),
            run_id="run",
        ).unwrap()
    for event in stream.snapshot().unwrap():
        observer(event)
    events = ledger.read()
    assert len(events) == 3 and observer.failures == 0
    assert "private" not in repr(events)
    assert all(e.trace_id == "run" and e.agent == "a" for e in events)
    rows = {e.kind: e for e in events}
    assert rows["model"].cost_nusd == 18
    assert rows["model"].parent_id == rows["agent"].event_id == rows["tool"].parent_id
    assert rows["tool"].score_bp == 0
    assert rows["agent"].score_bp == 10000
    stream.publish("run.failed", payload, run_id="run").unwrap()
    assert observer.failures == 1 and ledger.read() == events


def test_eval_projection() -> None:
    result = EvalResult(
        "private",
        False,
        0.375,
        actual_output="private",
        judge_rationale="private",
        duration_ms=1.8,
    )
    row = eval_event(result, kind="retrieval", **META)
    assert row.kind == "retrieval" and row.score_bp == 3750 and row.duration_ms == 2
    assert "private" not in repr(row) and row.status == "error"
    assert eval_event(EvalResult("case", True, 1), **META).status == "ok"


@pytest.mark.parametrize("score", [True, -0.00001, 1.00001, float("nan"), float("inf")])
def test_invalid_score(score: float) -> None:
    with pytest.raises(ValueError):
        eval_event(EvalResult("case", True, score), **META)


def test_workflow_exact_expectations() -> None:
    run = WorkflowRun(
        "run",
        "flow",
        "completed",
        {"private": True},
        ["a", "b"],
        None,
        1,
        2,
        retry_counts={"a": 2},
        branch_retry_counts={"c": 1},
    )
    row = workflow_event(
        run,
        expected_nodes=("a", "b"),
        max_retries=3,
        expected_state={"private": True},
        **META,
    )
    assert row.score_bp == 10000 and row.retries == 3 and row.workflow == "flow"
    assert "private" not in repr(row)
    assert workflow_event(run, expected_nodes=["b", "a"], **META).score_bp == 0
    assert (
        workflow_event(run, expected_nodes=["a", "b"], max_retries=2, **META).score_bp
        == 0
    )
    assert (
        workflow_event(
            run, expected_nodes=["a", "b"], expected_state={"missing": None}, **META
        ).score_bp
        == 0
    )
    run.status = "failed"
    assert workflow_event(run, expected_nodes=["a", "b"], **META).score_bp == 0
    run.retry_counts["a"] = -1
    with pytest.raises(ValueError):
        workflow_event(run, expected_nodes=["a", "b"], **META)


def test_distinct_runs_and_missing_trailer(ledger: Ledger) -> None:
    observer = AgentObserver(ledger, "worker", model="m")
    for run in ("first", "second"):
        stream = EventStream()
        stream.subscribe(observer).unwrap()
        stream.publish(
            "tool.completed",
            {"agent_id": "a", "tool": "lookup", "is_error": False},
            run_id=run,
        ).unwrap()
        stream.publish(
            "run.failed", {"agent_id": "a", "error": "private"}, run_id=run
        ).unwrap()
    rows = ledger.read()
    assert observer.failures == 0
    assert len({row.event_id for row in rows}) == 6
    assert {row.trace_id for row in rows} == {"first", "second"}
    assert all(row.cost_nusd is None for row in rows)
    assert "private" not in repr(rows)
