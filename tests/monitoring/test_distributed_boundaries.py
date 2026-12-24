"""Boundary and transaction checks for the local campaign collector."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from maple.autonomy.observability import SpanRecorder
from maple.monitoring.distributed import (
    EvaluationLedger,
    start_remote_span,
    trace_metadata,
)


@pytest.mark.parametrize("bad", ["A" * 32, "b" * 31, "c" * 32 + "\n", "z" * 32, 42])
def test_invalid_remote_ids_never_start_spans(bad: object) -> None:
    recorder = SpanRecorder()
    for field in ("trace", "span"):
        context = {"trace": "a" * 32, "span": "b" * 32, field: bad}
        with pytest.raises(ValueError):
            start_remote_span(recorder, "hop", {"mapleTrace": context})
    assert recorder.snapshot().unwrap() == []


def test_no_arbitrary_local_trace_export() -> None:
    span = SpanRecorder().start_span("local", trace_id="private").unwrap()
    with pytest.raises(ValueError):
        trace_metadata(span)


def test_invalid_configuration_creates_no_file(tmp_path: Path) -> None:
    path = tmp_path / "bad.sqlite"
    for roster in ((), ("a", "a"), ("x\n",), tuple(map(str, range(1025)))):
        with pytest.raises(ValueError):
            EvaluationLedger(path, roster)
    for window in (True, 0, 4097):
        with pytest.raises(ValueError):
            EvaluationLedger(path, ("a",), window=window)
    assert not path.exists()


def test_counter_failure_rolls_back_replay_slot(tmp_path: Path) -> None:
    path = tmp_path / "run.sqlite"
    ledger = EvaluationLedger(path, ("a",), window=1)
    first = {"sequence": 1, "passed": True}
    assert ledger.record("a", first)
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TRIGGER stop_update BEFORE UPDATE ON producers
                      BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="interrupted"):
        ledger.record("a", {"sequence": 2, "passed": False})
    with pytest.raises(ValueError, match="mismatch"):
        EvaluationLedger(path, ("a",), window=2)
    reopened = EvaluationLedger(path, ("a",), window=1)
    assert reopened.cursor("a") == 1
    assert not reopened.record("a", first)
    assert reopened.summary() == {"total": 1, "passed": 1, "failed": 0}
