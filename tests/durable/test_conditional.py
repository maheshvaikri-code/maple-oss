"""Durable choices, replay and an independent synthetic provider ledger."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from typing import Callable
from uuid import uuid4

import pytest

from maple.durable._conditional import ConditionalPlan
from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry

PLAN = ConditionalPlan("shipping", "1", ("standard", "express"))


@pytest.mark.parametrize(
    "routes",
    [(), ("a", "a"), ("",), ("x/y",), ("x" * 129,), tuple(map(str, range(17)))],
)
def test_invalid_routes(routes: tuple[str, ...]) -> None:
    with pytest.raises(DurableError, match="INVALID_ROUTES"):
        replace(PLAN, routes=routes)


@pytest.fixture
def client(durable_db: Database) -> DurableClient:
    ws = uuid4().hex
    durable_db.grant(durable_db.user, ws, "submitter")
    durable_db.grant("maple_test_worker", ws, "worker", "shipping@1")
    PLAN.define(durable_db, ws)
    return DurableClient(durable_db, ws)


def _unexpected(*args: object) -> str:
    pytest.fail("unexpected selector or provider call")


def _ready(client: DurableClient, rid: str) -> None:
    with client.db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.tasks SET available_at=now() "
            "WHERE run_id=%s AND state='ready'",
            (rid,),
        )
        assert cur.rowcount == 1


@pytest.mark.durable
def test_unknown_choice_never_dispatches(client: DurableClient) -> None:
    rid = PLAN.submit(client, "parcel", 1)["run_id"]
    worker_db = replace(client.db, user="maple_test_worker")
    handlers = dict.fromkeys(PLAN.routes, _unexpected)
    with PLAN.worker(
        worker_db, client.workspace, "node", lambda p: "unknown", handlers
    ) as worker:
        for attempt in range(3):
            if attempt:
                _ready(client, rid)
            assert worker.run_once()
        assert not worker.run_once()
    status = client.status(rid)
    assert status["state"] == "failed" and status["stage"] == 0


@pytest.mark.durable
def test_changed_routes_or_replay_refused(client: DurableClient) -> None:
    db, ws = client.db, client.workspace
    worker_db = replace(db, user="maple_test_worker")
    rid = PLAN.submit(client, "parcel", 1)["run_id"]
    before = client.history(rid)
    stale = replace(PLAN, routes=("standard", "freight"))
    with pytest.raises(DurableError, match="VERSION_CONFLICT"):
        stale.define(db, ws)
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        stale.submit(client, "parcel", 1)
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        stale.worker(
            worker_db, ws, "node", _unexpected, dict.fromkeys(stale.routes, _unexpected)
        )
    with pytest.raises(DurableError, match="INVALID_HANDLERS"):
        PLAN.worker(worker_db, ws, "node", _unexpected, {"express": _unexpected})
    with pytest.raises(DurableError, match="IDEMPOTENCY_CONFLICT"):
        PLAN.submit(client, "parcel", 2)
    assert client.history(rid) == before


@pytest.mark.durable
@pytest.mark.parametrize("priority,route", [(True, "express"), (False, "standard")])
def test_crash_after_provider_commit(
    client: DurableClient, tmp_path: Path, priority: bool, route: str
) -> None:
    db, ws = client.db, client.workspace
    worker_db = replace(db, user="maple_test_worker")
    receipt = PLAN.submit(client, "parcel", priority)
    rid = receipt["run_id"]
    with PLAN.worker(
        worker_db,
        ws,
        "first",
        lambda p: "express" if p else "standard",
        dict.fromkeys(PLAN.routes, _unexpected),
    ) as worker:
        assert worker.run_once()
    task = client.status(rid)["tasks"][0]
    assert task["name"] == "effect"

    with closing(sqlite3.connect(tmp_path / "provider.db")) as provider:
        provider.execute(
            "CREATE TABLE receipts (key TEXT PRIMARY KEY, route TEXT, priority INTEGER)"
        )

        def book(value: object, key: str) -> str:
            with provider:
                provider.execute(
                    "INSERT INTO receipts VALUES (?,?,?) ON CONFLICT(key) DO NOTHING",
                    (key, route, value),
                )
            return key

        # Lose the process between an independent commit and finish_task.
        token = Registry(worker_db, ws).register("lost", ["shipping@1"])
        claim = worker_db.call(
            "claim_task", ws, "lost", token, "shipping@1", 30, '["effect"]'
        )
        assert list(claim["prior"].values()) == [route]
        assert book(claim["payload"], claim["effect_key"]) == task["task_id"]
        with db._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.tasks SET lease_until=now() WHERE task_id=%s",
                (task["task_id"],),
            )
            assert cur.rowcount == 1
        assert PLAN.submit(client, "parcel", priority) == receipt
        handlers: dict[str, Callable[[object, str], str]] = dict.fromkeys(
            PLAN.routes, _unexpected
        )
        handlers[route] = book
        with PLAN.worker(worker_db, ws, "replacement", _unexpected, handlers) as worker:
            handlers[route] = _unexpected
            assert worker.run_once()
            assert not worker.run_once()
        assert provider.execute("SELECT * FROM receipts").fetchall() == [
            (task["task_id"], route, priority)
        ]
    assert client.result(rid) == {"effect": {"route": route, "result": task["task_id"]}}
    before = client.history(rid)
    with pytest.raises(DurableError, match="STALE_LEASE"):
        worker_db.call(
            "finish_task",
            ws,
            "lost",
            token,
            task["task_id"],
            claim["generation"],
            "success",
            json.dumps("late"),
        )
    assert PLAN.submit(client, "parcel", priority) == receipt
    assert client.history(rid) == before


@pytest.mark.durable
def test_unknown_effect_requires_operator(client: DurableClient) -> None:
    db, ws = client.db, client.workspace
    worker_db = replace(db, user="maple_test_worker")
    rid = PLAN.submit(client, "parcel", 1)["run_id"]
    keys: list[str] = []

    def timeout(payload: object, key: str) -> None:
        keys.append(key)
        raise TimeoutError

    with PLAN.worker(
        worker_db,
        ws,
        "node",
        lambda p: "express",
        {"express": timeout, "standard": _unexpected},
    ) as worker:
        assert worker.run_once()
        for attempt in range(3):
            if attempt:
                _ready(client, rid)
            assert worker.run_once()
        assert not worker.run_once()
    paused = client.status(rid)
    assert paused["state"] == "needs_reconciliation"
    assert keys == [paused["tasks"][0]["task_id"]] * 3
    verified = {"route": "express", "result": "receipt"}
    with pytest.raises(DurableError, match="FORBIDDEN"):
        client.resolve(rid, paused["revision"], "checked", verified)
    db.grant(db.user, ws, "operator")
    client.resolve(rid, paused["revision"], "checked", verified)
    assert client.result(rid) == {"effect": verified}


@pytest.mark.durable
def test_invalid_persisted_route_stops_before_provider(client: DurableClient) -> None:
    db, ws = client.db, client.workspace
    worker_db = replace(db, user="maple_test_worker")
    rid = PLAN.submit(client, "parcel", 1)["run_id"]
    # A misconfigured worker can report arbitrary JSON through the raw protocol.
    token = Registry(worker_db, ws).register("old", ["shipping@1"])
    claim = worker_db.call(
        "claim_task",
        ws,
        "old",
        token,
        "shipping@1",
        30,
        json.dumps([PLAN.steps()[0][0]["name"]]),
    )
    worker_db.call(
        "finish_task",
        ws,
        "old",
        token,
        claim["task_id"],
        claim["generation"],
        "success",
        json.dumps("undeclared"),
    )
    with PLAN.worker(
        worker_db, ws, "node", _unexpected, dict.fromkeys(PLAN.routes, _unexpected)
    ) as worker:
        assert worker.run_once()
    assert client.history(rid)[-1]["kind"] == "retry_scheduled"
