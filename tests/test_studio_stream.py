"""Contract and scheduling checks for the private Studio collector."""

from __future__ import annotations

import json
from threading import Event
from unittest.mock import Mock

import pytest

from tools import _studio_stream as stream
from tools._studio_control_metrics import project

SCOPE = ("demo", "dev", "west")
RULES = dict(queue=3, errors=2, capacity=80, slo_bp=9900, sla_bp=9800)
FRAME = (
    b'{"tenant":"demo","workspace":"dev","cluster":"west","at":123,'
    b'"sources":[{"name":"runtime","status":"ok"},{"name":"policy","status":"ok"},'
    b'{"name":"observe","status":"disabled"}],"runtime":{"queued":0,"active":2,'
    b'"needs_reconciliation":0},"nodes":{},"observe":null}\n'
)


def sample() -> dict:
    data = stream.decode(FRAME, *SCOPE, 123)
    data["sources"][2]["status"] = "recovered"
    data["observe"] = dict(
        used=2, capacity=10, errors=0, partial=False, tokens=None, cost_nusd="0"
    )
    return data


@pytest.mark.parametrize(
    "line",
    [
        b"",
        FRAME[:-1],
        FRAME + b"\n",
        FRAME + FRAME,
        FRAME + b"x",
        FRAME.replace(b"123", b"true"),
        FRAME.replace(b"123", b"NaN"),
        FRAME.replace(b'"active":2', b'"active":2,"active":2'),
        FRAME.replace(b"{}", b'{"private":{}}'),
        FRAME.replace(b'"ok"', b'"unavailable"'),
        FRAME.replace(b'"ok"', b'"ok","id":1'),
        FRAME.replace(b"demo", b"\xff"),
        FRAME.replace(b'"observe":null', b'"x":null'),
        b'{"x":' + b"[" * 1500 + b"]" * 1500 + b"}\n",
    ],
)
def test_invalid_frame(line: bytes) -> None:
    with pytest.raises(ValueError):
        stream.decode(line, *SCOPE, 123)


def test_binding_and_bounds() -> None:
    data = stream.decode(FRAME, *SCOPE, 120_123)
    assert stream.encode(data, *SCOPE) == FRAME
    padded = FRAME.rjust(4096)
    assert stream.decode(padded, *SCOPE, 123) == data
    for now in (122, 120_124, True):
        with pytest.raises(ValueError):
            stream.decode(FRAME, *SCOPE, now)
    with pytest.raises(ValueError):
        stream.decode(b" " + padded, *SCOPE, 123)
    for index in range(3):
        changed = list(SCOPE)
        changed[index] = "other"
        with pytest.raises(ValueError):
            stream.decode(FRAME, changed[0], changed[1], changed[2], 123)
        changed[index] = ""
        with pytest.raises(ValueError):
            stream.encode(data, *changed)


@pytest.mark.parametrize("partial", [True, False])
def test_projection_roundtrip_and_minimization(partial: bool) -> None:
    data = sample()
    data["observe"].update(partial=partial, tokens="9" * 25, traces=["private"])
    data["nodes"]["private"] = {"allowed": 2}
    data["runtime"]["private"] = 5
    data["sources"][1]["latency_ms"] = 99
    data["incidents"] = ["private"]
    line = stream.encode(data, *SCOPE)
    assert b"private" not in line and b"latency" not in line
    result = stream.decode(line, *SCOPE, 123)
    assert project(result, RULES) == project(data, RULES)
    assert stream.encode(result, *SCOPE) == line


def test_preserve_unavailable_sources() -> None:
    data = sample()
    data.update(runtime=None, observe=None, nodes=None)
    for source in data["sources"]:
        source["status"] = "unavailable"
    assert stream.decode(stream.encode(data, *SCOPE), *SCOPE, 123) == data


@pytest.mark.parametrize(
    "change",
    [
        {"used": True},
        {"capacity": 0},
        {"errors": 2**53},
        {"partial": 1},
        {"partial": True, "tokens": "private"},
        {"cost_nusd": "9" * 4096},
    ],
)
def test_bad_observe(change: dict) -> None:
    data = sample()
    data["observe"].update(change)
    with pytest.raises(ValueError):
        stream.encode(data, *SCOPE)
    with pytest.raises(ValueError):
        stream.decode(
            json.dumps(
                dict(data, tenant="demo", workspace="dev", cluster="west")
            ).encode()
            + b"\n",
            *SCOPE,
            123,
        )


def test_explicit_nulls_required() -> None:
    data = sample()
    del data["observe"]["tokens"]
    with pytest.raises(ValueError):
        stream.encode(data, *SCOPE)


def test_cadence(monkeypatch: pytest.MonkeyPatch) -> None:
    # Simulate 0.5s then 3s work on a 2s period.
    clock = Mock(side_effect=[0, 0.5, 2, 5, 5, 5])
    monkeypatch.setattr(stream, "monotonic", clock)
    stop = Event()
    waits = Mock(return_value=False)
    monkeypatch.setattr(stop, "wait", waits)
    emit = Mock()
    assert stream.run(dict, emit, stop, 2, 3) == 3
    assert emit.call_count == 3
    assert [call.args[0] for call in waits.call_args_list] == [1.5, 0]


def test_recovery_and_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    stop = Event()
    waits = []

    def wait(delay: float) -> bool:
        waits.append(delay)
        if len(waits) == 7:
            stop.set()
        return stop.is_set()

    monkeypatch.setattr(stop, "wait", wait)
    monkeypatch.setattr(stream, "monotonic", lambda: 0)
    read = Mock(side_effect=[TimeoutError()] * 5 + [{}, ConnectionError()])
    emit = Mock()
    assert stream.run(read, emit, stop, 1) == 1
    emit.assert_called_once_with({})
    assert waits == [1, 2, 4, 8, 8, 1, 1]
    assert stream.run(read, emit, stop, 1) == 0


def test_failure_boundaries() -> None:
    stop = Event()
    emit = Mock(side_effect=TimeoutError())
    assert stream.run(Mock(side_effect=TimeoutError()), emit, stop, 1, 1) == 0
    emit.assert_not_called()
    with pytest.raises(TimeoutError):
        stream.run(dict, emit, stop, 1, 1)
    with pytest.raises(ValueError):
        stream.run(Mock(side_effect=ValueError()), emit, stop, 1, 1)


@pytest.mark.parametrize(
    "interval,limit",
    [(0, 1), (float("nan"), 1), (float("inf"), 1), (True, 1), (1, -1), (1, True)],
)
def test_invalid_schedule(interval: float, limit: int) -> None:
    with pytest.raises(ValueError):
        stream.run(dict, Mock(), Event(), interval, limit)


def test_cancel_during_sample() -> None:
    stop = Event()
    emit = Mock()

    def read() -> dict:
        stop.set()
        return {}

    assert stream.run(read, emit, stop, 1) == 0
    emit.assert_not_called()
