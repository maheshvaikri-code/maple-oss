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
    assert worker.get_statistics()["lease_losses_total"] == int(stale)
    assert worker.get_statistics()["stale_owner_refusals_total"] == int(stale)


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
    assert worker.get_statistics()["lease_losses_total"] == 1
    assert worker.get_statistics()["stale_owner_refusals_total"] == 0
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


def test_worker_statistics_include_idle_and_failed_polls(
    db: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 100.0
    monkeypatch.setattr("maple.durable.worker.monotonic", lambda: now)
    replies = iter([None, DurableError("STALE_AGENT"), _reply("claim_task")])

    def reply(name: str, *args: object) -> object:
        nonlocal now
        if name == "claim_task":
            now += 0.25
            result = next(replies)
            if isinstance(result, Exception):
                raise result
            return result
        return _reply(name, *args)

    db.call.side_effect = reply
    with _worker(db, Mock(return_value=None)) as worker:
        assert not any(worker.get_statistics().values())
        assert not worker.run_once()
        with pytest.raises(DurableError, match="STALE_AGENT"):
            worker.run_once()
        assert worker.run_once()
    stats = worker.get_statistics()
    assert stats == {
        "claim_polls_total": 3,
        "claim_errors_total": 1,
        "claims_total": 1,
        "claim_latency_seconds": 0.25,
        "claim_latency_seconds_total": 0.75,
        "lease_losses_total": 0,
        "stale_owner_refusals_total": 1,
        "recovery_starts_total": 0,
        "recovery_start_seconds": 0,
        "recovery_start_seconds_total": 0,
    }
    stats.clear()
    assert worker.get_statistics()["claims_total"] == 1


@pytest.mark.parametrize(
    "operation,code,losses,refusals",
    [
        ("renew_task", "STALE_LEASE", 1, 1),
        ("renew_task", "DATABASE_UNAVAILABLE", 1, 0),
        ("finish_task", "STALE_AGENT", 1, 1),
        ("finish_task", "DATABASE_UNAVAILABLE", 0, 0),
    ],
)
def test_worker_statistics_separate_lost_authority_from_uncertain_commit(
    db: Mock, operation: str, code: str, losses: int, refusals: int
) -> None:
    def reply(name: str, *args: object) -> object:
        if name == operation:
            raise DurableError(code)
        return _reply(name, *args)

    db.call.side_effect = reply
    with _worker(db, Mock(return_value=None)) as worker:
        with pytest.raises(DurableError, match=code):
            worker.run_once()
    stats = worker.get_statistics()
    assert stats["lease_losses_total"] == losses
    assert stats["stale_owner_refusals_total"] == refusals


def test_recovery_statistics_available_during_handler(
    db: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    from maple.monitoring.metrics import MetricsRegistry, MetricType

    now = 100.0
    monkeypatch.setattr("maple.durable.worker.monotonic", lambda: now)
    registry = MetricsRegistry()
    samples: list = []

    def reply(name: str, *args: object) -> object:
        nonlocal now
        value = _reply(name, *args)
        if name == "claim_task":
            now += 1
            assert isinstance(value, dict)
            value["recovery_seconds"] = 0.5
        if name == "renew_task":
            now += 0.25
        return value

    db.call.side_effect = reply
    handler = Mock(side_effect=lambda *_: samples.extend(registry.collect()))
    with _worker(db, handler) as worker:
        registry.register("worker", worker.get_statistics)
        assert worker.run_once()
    exported = {s.name: s for s in samples if s.name.startswith("maple_worker_")}
    assert len(exported) == len(worker.get_statistics())
    assert exported["maple_worker_recovery_start_seconds"].value == 0.75
    assert exported["maple_worker_recovery_starts_total"].value == 1
    for name, sample in exported.items():
        assert not sample.labels
        kind = MetricType.COUNTER if name.endswith("_total") else MetricType.GAUGE
        assert sample.metric_type == kind


@pytest.mark.parametrize(
    "value", [None, False, -1, "25", 10**400, float("inf"), float("nan")]
)
def test_bad_optional_timing_does_not_change_delivery(db: Mock, value: object) -> None:
    claim = _reply("claim_task")
    assert isinstance(claim, dict)
    claim["recovery_seconds"] = value
    db.call.side_effect = ["token", claim, True, True, True]
    handler = Mock(return_value=1)
    with _worker(db, handler) as worker:
        assert worker.run_once()
    handler.assert_called_once()
    assert worker.get_statistics()["recovery_starts_total"] == 0


@pytest.mark.durable
def test_recovery_start_from_postgres_expiry(durable_db: Database) -> None:
    from uuid import uuid4

    from maple.durable import DurableClient, Registry

    ws = "timing-" + uuid4().hex
    plan = [[{"name": "echo", "policy": "pure"}]]
    durable_db.define(ws, "demo", "1", plan)
    durable_db.grant(durable_db.user, ws, "submitter")
    durable_db.grant(durable_db.user, ws, "worker", "demo@1")
    client = DurableClient(durable_db, ws)
    rid = client.submit("key", "demo", "1", "hello", plan)["run_id"]
    registry = Registry(durable_db, ws)
    token = registry.register("old", ["demo@1"])
    claimed = durable_db.call("claim_task", ws, "old", token, "demo@1", 30, '["echo"]')
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.tasks SET lease_until=now()-interval '2 seconds' "
            "WHERE task_id=%s",
            (claimed["task_id"],),
        )
    with DurableWorker(
        durable_db,
        ws,
        "new",
        "demo",
        "1",
        {"echo": lambda payload, prior, key: payload},
    ) as replacement:
        assert replacement.run_once()
        assert not replacement.run_once()
    registry.withdraw("old", token)
    stats = replacement.get_statistics()
    assert stats["recovery_starts_total"] == 1
    assert stats["recovery_start_seconds"] >= 2
    assert stats["recovery_start_seconds_total"] == stats["recovery_start_seconds"]
    assert client.result(rid) == {"echo": "hello"}
