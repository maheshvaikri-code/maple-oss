"""Worker contract tests with an in-memory authority boundary."""

from __future__ import annotations

import json
from threading import Event
from unittest.mock import Mock, call

import pytest

from maple.durable.db import Database, DurableError
from maple.durable.worker import DurableWorker


@pytest.fixture
def db() -> Mock:
    db = Mock(spec=Database)
    db.call.side_effect = _reply
    return db


def _reply(name: str, *args: object) -> object:
    if name == "register_agent":
        return "token"
    if name == "claim_task":
        return dict(
            task_id="task",
            generation=4,
            name="echo",
            policy="keyed",
            payload=["value"],
            prior={"read": 2},
            effect_key="key",
        )
    return True


def _worker(db: Mock, handler: Mock, lease: int = 15) -> DurableWorker:
    return DurableWorker(db, "lab", "node", "demo", "1", {"echo": handler}, lease)


@pytest.mark.parametrize("lease", [True, 0, 301, 1.5])
def test_bad_lease_does_not_register(db: Mock, lease: int) -> None:
    with pytest.raises(DurableError, match="INVALID_LEASE"):
        _worker(db, Mock(), lease)
    db.call.assert_not_called()


def test_lifecycle_and_fenced_completion(db: Mock) -> None:
    handler = Mock(return_value="é" * 32767)
    worker = _worker(db, handler)
    with pytest.raises(DurableError, match="WORKER_INACTIVE"):
        worker.run_once()
    with worker:
        assert worker.run_once()
    handler.assert_called_once_with(["value"], {"read": 2}, "key")
    assert db.call.call_args_list == [
        call("register_agent", "lab", "node", '["demo@1"]', 45),
        call("claim_task", "lab", "node", "token", "demo@1", 15, '["echo"]'),
        call("renew_task", "lab", "node", "token", "task", 4, 15),
        call(
            "finish_task",
            "lab",
            "node",
            "token",
            "task",
            4,
            "success",
            json.dumps(handler.return_value, ensure_ascii=False),
        ),
        call("withdraw_agent", "lab", "node", "token"),
    ]


@pytest.mark.parametrize(
    "result",
    [
        ValueError("secret"),
        float("nan"),
        object(),
        "é" * 32768,
        {"x": {1: 2}},
        "\x00",
        "\ud800",
    ],
)
def test_handler_failure_reports_only_null(db: Mock, result: object) -> None:
    handler = Mock(return_value=result)
    if isinstance(result, Exception):
        handler.side_effect = result
    with _worker(db, handler) as worker:
        assert worker.run_once()
        db.call.assert_called_with(
            "finish_task", "lab", "node", "token", "task", 4, "error", "null"
        )


def test_idle_does_not_invoke_handler(db: Mock) -> None:
    db.call.side_effect = ["token", None, True]
    handler = Mock()
    with _worker(db, handler) as worker:
        assert not worker.run_once()
    handler.assert_not_called()


def test_concurrent_claim_blocked(db: Mock) -> None:
    errors: list[str] = []

    def nested() -> None:
        try:
            worker.run_once()
        except DurableError as exc:
            errors.append(exc.code)

    with _worker(db, Mock(side_effect=lambda *_: nested())) as worker:
        assert worker.run_once()
    assert errors == ["WORKER_BUSY"]


@pytest.mark.parametrize("stale", [True, False])
def test_renewal_while_handler_runs(db: Mock, stale: bool) -> None:
    renewed = Event()

    def reply(name: str, *args: object) -> object:
        if name == "renew_task" and handler.called:
            renewed.set()
            if stale:
                raise DurableError("STALE_TASK")
        return _reply(name, *args)

    db.call.side_effect = reply
    handler = Mock(side_effect=lambda *_: renewed.wait(timeout=4))
    with _worker(db, handler, 1) as worker:
        if stale:
            with pytest.raises(DurableError, match="STALE_TASK"):
                worker.run_once()
            assert not any(c.args[0] == "finish_task" for c in db.call.call_args_list)
        else:
            assert worker.run_once()
            assert db.call.call_args.args[-2:] == ("success", "true")
    db.call.assert_any_call("renew_task", "lab", "node", "token", "task", 4, 1)


def test_idle_registration_renews_and_stops(
    db: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    renewed = Event()
    stop = Event()
    wait = stop.wait

    def tick(timeout: float) -> bool:
        return wait(timeout) if renewed.is_set() else False

    def reply(name: str, *args: object) -> object:
        if name == "renew_agent":
            renewed.set()
        return _reply(name, *args)

    monkeypatch.setattr(stop, "wait", tick)
    monkeypatch.setattr("maple.durable.worker.Event", lambda: stop)
    db.call.side_effect = reply
    with _worker(db, Mock(), 1):
        assert renewed.wait(timeout=4)
    assert stop.is_set()
    db.call.assert_any_call("renew_agent", "lab", "node", "token", 30)
    db.call.assert_called_with("withdraw_agent", "lab", "node", "token")


def test_stale_finish_propagates_without_retry(db: Mock) -> None:
    db.call.side_effect = [
        "token",
        _reply("claim_task"),
        True,
        DurableError("STALE_TASK"),
        True,
    ]
    handler = Mock(return_value=None)
    with pytest.raises(DurableError, match="STALE_TASK"):
        with _worker(db, handler) as worker:
            worker.run_once()
    handler.assert_called_once()
    assert [c.args[0] for c in db.call.call_args_list] == [
        "register_agent",
        "claim_task",
        "renew_task",
        "finish_task",
        "withdraw_agent",
    ]


@pytest.mark.parametrize("delayed", ["claim_task", "renew_task"])
def test_expired_dispatch_deadline_refuses_handler(
    db: Mock, monkeypatch: pytest.MonkeyPatch, delayed: str
) -> None:
    now = 100.0
    monkeypatch.setattr("maple.durable.worker.monotonic", lambda: now)

    def reply(name: str, *args: object) -> object:
        nonlocal now
        if name == delayed:
            now += 15
        return _reply(name, *args)

    db.call.side_effect = reply
    handler = Mock()
    with _worker(db, handler) as worker:
        with pytest.raises(DurableError, match="STALE_LEASE"):
            worker.run_once()
    handler.assert_not_called()
    assert not any(c.args[0] == "finish_task" for c in db.call.call_args_list)


def test_fence_lost_after_claim_refuses_handler(db: Mock) -> None:
    db.call.side_effect = [
        "token",
        _reply("claim_task"),
        DurableError("STALE_LEASE"),
        True,
    ]
    handler = Mock()
    with _worker(db, handler) as worker:
        with pytest.raises(DurableError, match="STALE_LEASE"):
            worker.run_once()
    handler.assert_not_called()
    db.call.assert_any_call("renew_task", "lab", "node", "token", "task", 4, 15)
    assert not any(c.args[0] == "finish_task" for c in db.call.call_args_list)
