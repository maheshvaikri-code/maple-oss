# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Tests for the opt-in, payload-free operations telemetry boundary."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import pytest

from maple.operations.telemetry import Recorder, RotatingJSONL

EVENT = dict(
    request_id="a" * 32,
    trace_id="b" * 32,
    component="web",
    status=200,
    timestamp_ms=1_700_000_000_000,
    duration_ms=3,
)


@pytest.mark.parametrize(
    "change",
    [
        {"token": "secret"},
        {"component": "web\nsecret"},
        {"component": []},
        {"request_id": "a" * 31},
        {"trace_id": "A" * 32},
        {"request_id": "0" * 32},
        {"status": 99},
        {"status": 600},
        {"status": 200.0},
        {"duration_ms": True},
        {"timestamp_ms": -1},
        {"timestamp_ms": 2**63},
    ],
)
def test_invalid_event_has_no_effect(change: dict) -> None:
    sink, tracer = Mock(), Mock()
    recorder = Recorder(sink=sink, tracer=tracer)
    before = recorder.prometheus()
    with pytest.raises(ValueError) as caught:
        recorder.record(dict(EVENT, **change))
    assert "secret" not in str(caught.value)
    assert not recorder.snapshot()
    assert recorder.prometheus() == before
    sink.assert_not_called()
    tracer.start_span.assert_not_called()


def test_history_is_bounded_detached_and_ordered() -> None:
    with pytest.raises(ValueError):
        Recorder(0)
    lines: list[str] = []
    recorder = Recorder(2, sink=lines.append)
    for status in (100, 429, 599):
        event = dict(EVENT, status=status)
        recorder.record(event)
        event.clear()
    recorder.snapshot()[0].clear()
    assert recorder.snapshot() == [dict(EVENT, status=s) for s in (429, 599)]
    assert [json.loads(x) for x in lines] == [
        dict(EVENT, status=s) for s in (100, 429, 599)
    ]
    assert 'status="100"} 1\n' in recorder.prometheus()


def test_concurrent_exports_never_retry_or_leak_errors() -> None:
    def fail(line: str) -> None:
        assert recorder.snapshot()
        raise RuntimeError("secret")

    recorder = Recorder(4, sink=fail, tracer=object())
    events = [dict(EVENT, request_id=f"{i:032x}") for i in range(1, 501)]
    with ThreadPoolExecutor(8) as workers:
        list(workers.map(recorder.record, events))
    metrics = recorder.prometheus()
    assert len(recorder.snapshot()) == 4
    assert metrics.count('component="web"') == 2
    assert 'status="200"} 500\n' in metrics
    assert 'component="web"} 1.500\n' in metrics
    for exporter in ("sink", "trace"):
        assert f"maple_operations_{exporter}_errors_total 500\n" in metrics
    assert all(x not in metrics for x in ("secret", "a" * 32, "b" * 32))


def test_host_tracer_correlates_without_exception_capture() -> None:
    tracer = Mock()
    sink = Mock(side_effect=OSError("secret"))
    recorder = Recorder(sink=sink, tracer=tracer)
    recorder.record(dict(EVENT, status=503))
    sink.assert_called_once()
    try:
        from opentelemetry import trace
    except ImportError:
        # A base installation must still retain and count the request.
        assert "trace_errors_total 1\n" in recorder.prometheus()
        assert recorder.snapshot() == [dict(EVENT, status=503)]
        return
    tracer.start_span.assert_called_once()
    call = tracer.start_span.call_args
    assert call.args == ("maple.web",)
    parent = trace.get_current_span(call.kwargs["context"]).get_span_context()
    assert parent.is_valid and parent.trace_id == int("b" * 32, 16)
    assert call.kwargs["attributes"] == {
        "maple.request_id": "a" * 32,
        "http.response.status_code": 503,
    }
    assert call.kwargs["start_time"] == 1_700_000_000_000_000_000
    span = tracer.start_span.return_value
    span.set_status.assert_called_once_with(trace.StatusCode.ERROR)
    span.end.assert_called_once_with(end_time=1_700_000_000_003_000_000)
    assert "trace_errors_total 0\n" in recorder.prometheus()


def test_rotate_on_exact_byte_boundary_and_restart(tmp_path: Path) -> None:
    path = tmp_path / "operations"
    size = len(json.dumps(EVENT, separators=(",", ":"))) + 1
    for status in range(200, 205):
        sink = RotatingJSONL(path, size, 2)
        Recorder(sink=sink).record(dict(EVENT, status=status))
    files = sorted(tmp_path.iterdir())
    assert [json.loads(p.read_bytes())["status"] for p in files] == [
        204,
        203,
        202,
    ]
    for file in files:
        assert file.stat().st_size == size
        if os.name == "posix":
            assert file.stat().st_mode & 0o077 == 0
    recorder = Recorder(sink=RotatingJSONL(path, size - 1))
    recorder.record(EVENT)
    assert "sink_errors_total 1\n" in recorder.prometheus()
    assert json.loads(path.read_bytes())["status"] == 204


def test_unsafe_destination_is_untouched(tmp_path: Path) -> None:
    recorder = Recorder(sink=RotatingJSONL(tmp_path))
    recorder.record(EVENT)
    assert "sink_errors_total 1\n" in recorder.prometheus()
    assert list(tmp_path.iterdir()) == []
