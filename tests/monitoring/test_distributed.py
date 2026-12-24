"""Trace and evaluation handoff across independent collector lifetimes."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from maple.autonomy.evaluation import EvalResult
from maple.autonomy.observability import SpanRecorder
from maple.core.message import Message
from maple.monitoring.distributed import (
    EvaluationLedger,
    evaluation_frame,
    start_remote_span,
    trace_metadata,
)


def test_two_remote_hops_share_only_span_ids() -> None:
    root = SpanRecorder().start_span("root", attributes={"user": "private"}).unwrap()
    original = {"correlationId": "opaque"}
    metadata = trace_metadata(root, original)
    assert original == {"correlationId": "opaque"}
    assert "private" not in json.dumps(metadata)
    sent = Message("TASK", sender="a", receiver="b", metadata=metadata)
    received = Message.from_json(sent.to_json())
    child = start_remote_span(SpanRecorder(), "worker", received.metadata).unwrap()
    assert child.trace_id == root.trace_id
    assert child.attributes["remote_span_id"] == root.span_id
    grandchild = start_remote_span(
        SpanRecorder(), "result", trace_metadata(child)
    ).unwrap()
    assert grandchild.trace_id == root.trace_id
    assert grandchild.attributes["remote_span_id"] == child.span_id


@pytest.mark.parametrize("bad", [None, 1, {}, {"trace": "a"}, {"span": "a\n"}])
def test_reject_malformed_context(bad: object) -> None:
    recorder = SpanRecorder()
    with pytest.raises(ValueError):
        start_remote_span(recorder, "worker", {"mapleTrace": bad})
    assert recorder.snapshot().unwrap() == []


def frame(seq: int = 1, passed: bool = True) -> dict[str, object]:
    return evaluation_frame(
        seq,
        EvalResult(
            case_id="private-case",
            passed=passed,
            score=0.25,
            actual_output="private-text",
            judge_rationale="private-notes",
        ),
    )


def test_restart_gap_conflict_and_retention(tmp_path: Path) -> None:
    path = tmp_path / "run.sqlite"
    ledger = EvaluationLedger(path, ("alpha", "beta"), window=2)
    assert "private" not in json.dumps(frame())
    assert ledger.record("alpha", frame())
    reopened = EvaluationLedger(path, ("beta", "alpha"), window=2)
    assert not reopened.record("alpha", frame())
    with pytest.raises(ValueError, match="conflict"):
        reopened.record("alpha", frame(passed=False))
    with pytest.raises(ValueError, match="gap"):
        reopened.record("alpha", frame(3))
    assert reopened.cursor("alpha") == 1
    assert reopened.record("beta", frame(passed=False))
    assert ledger.record("alpha", frame(2))
    assert ledger.record("alpha", frame(3))
    with pytest.raises(ValueError, match="expired"):
        ledger.record("alpha", frame())
    assert not ledger.record("alpha", frame(2))
    assert reopened.summary() == {"total": 4, "passed": 3, "failed": 1}
    assert b"private" not in path.read_bytes()
    with pytest.raises(ValueError):
        EvaluationLedger(path, ("alpha",), window=2)


def test_concurrent_duplicate_reports(tmp_path: Path) -> None:
    ledger = EvaluationLedger(tmp_path / "run.sqlite", ("agent",))
    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(lambda _: ledger.record("agent", frame()), range(16))) == 1
    assert ledger.summary()["total"] == 1


@pytest.mark.parametrize("bad", [0, True, -1, 2**64, 1.0, "1"])
def test_malformed_sequence_fails_closed(tmp_path: Path, bad: object) -> None:
    ledger = EvaluationLedger(tmp_path / "run.sqlite", ("agent",))
    with pytest.raises(ValueError):
        ledger.record("agent", dict(frame(), sequence=bad))
    with pytest.raises(ValueError):
        ledger.record("agent", dict(frame(), passed=1))
    with pytest.raises(ValueError):
        ledger.record("agent", dict(frame(), notes="private"))
    with pytest.raises(ValueError):
        ledger.record("other", frame())
    assert ledger.cursor("agent") == 0
