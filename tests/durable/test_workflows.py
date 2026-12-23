"""Durable workflow transitions on a real, isolated PostgreSQL authority."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event
from typing import Any
from uuid import uuid4

import pytest

from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry
from maple.durable.worker import DurableWorker

pytestmark = pytest.mark.durable


@pytest.fixture
def client(durable_db: Database) -> DurableClient:
    ws = "pilot-" + uuid4().hex
    durable_db.grant(durable_db.user, ws, "submitter")
    durable_db.grant(durable_db.user, ws, "operator")
    durable_db.grant(durable_db.user, ws, "worker", "ticket@1")
    return DurableClient(durable_db, ws)


@pytest.fixture
def approver(client: DurableClient) -> DurableClient:
    db = replace(client.db, user="maple_test_approver")
    client.db.grant(db.user, client.workspace, "approver")
    return DurableClient(db, client.workspace)


def _start(client: DurableClient, steps: list[list[dict[str, Any]]]) -> str:
    client.db.define(client.workspace, "ticket", "1", steps)
    rid = client.submit("request", "ticket", "1", "access", steps)["run_id"]
    assert isinstance(rid, str)
    return rid


def _due(client: DurableClient, rid: str) -> None:
    # Advance only this test's ready task, independent of the random retry jitter.
    with client.db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.tasks SET available_at=clock_timestamp() "
            "WHERE run_id=%s AND state='ready'",
            (rid,),
        )
        assert cur.rowcount == 1


def test_receipt_conflicts_and_version_pinning(client: DurableClient) -> None:
    db, ws = client.db, client.workspace
    steps = [[{"name": "post", "policy": "keyed"}]]
    changed = [[{"name": "post", "policy": "pure"}]]
    for version in ("1", "2"):
        db.define(ws, "ticket", version, steps)
    db.grant(db.user, ws, "worker", "ticket@2")

    receipt = client.submit("request", "ticket", "1", "access", steps)
    rid = receipt["run_id"]
    assert receipt["version"] == "1" and receipt["accepted_at"]
    before = client.history(rid)
    with pytest.raises(DurableError, match="VERSION_CONFLICT"):
        db.define(ws, "ticket", "1", changed)
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        client.submit("other", "ticket", "1", "access", changed)
    with pytest.raises(DurableError, match="IDEMPOTENCY_CONFLICT"):
        client.submit("request", "ticket", "1", "different", steps)
    with pytest.raises(DurableError, match="IDEMPOTENCY_CONFLICT"):
        client.submit("request", "ticket", "2", "access", steps)
    with pytest.raises(DurableError, match="RESULT_NOT_READY"):
        client.result(rid)

    handlers = {"post": lambda payload, prior, key: payload}
    with DurableWorker(db, ws, "new", "ticket", "2", handlers) as worker:
        assert not worker.run_once()
    assert client.history(rid) == before
    with DurableWorker(db, ws, "compatible", "ticket", "1", handlers) as worker:
        assert worker.run_once()
        assert not worker.run_once()
    resumed = DurableClient(db, ws)
    assert resumed.submit("request", "ticket", "1", "access", steps) == receipt
    assert resumed.result(rid) == {"post": "access"}
    assert "access" not in str(resumed.history(rid))


def test_concurrent_branches_join_once_after_both_commit(client: DurableClient) -> None:
    rid = _start(
        client,
        [
            [{"name": "left", "policy": "pure"}, {"name": "right", "policy": "pure"}],
            [{"name": "join", "policy": "pure", "delay_seconds": 60}],
        ],
    )
    entered, release = Event(), Event()

    def left(payload: str, prior: dict, key: str) -> str:
        entered.set()
        if not release.wait(timeout=10):
            raise TimeoutError
        return payload.upper()

    db, ws = client.db, client.workspace
    handlers = {
        "right": lambda payload, prior, key: len(payload),
        "join": lambda payload, prior, key: prior,
    }
    a = DurableWorker(db, ws, "a", "ticket", "1", {"left": left})
    b = DurableWorker(db, ws, "b", "ticket", "1", handlers)
    with a, b, ThreadPoolExecutor(1) as pool:
        pending = pool.submit(a.run_once)
        try:
            assert entered.wait(timeout=10)
            assert b.run_once()
            assert not b.run_once()
            tasks = client.status(rid)["tasks"]
            assert {t["name"]: t["state"] for t in tasks} == {
                "left": "leased",
                "right": "completed",
            }
        finally:
            release.set()
        assert pending.result(timeout=10)
        assert not b.run_once()
        assert client.status(rid)["tasks"][0]["name"] == "join"

    _due(client, rid)
    with DurableWorker(db, ws, "resume", "ticket", "1", handlers) as resumed:
        assert resumed.run_once()
        assert not resumed.run_once()
    assert client.result(rid) == {"join": {"left": "ACCESS", "right": 6}}
    events = client.history(rid)
    assert [e["revision"] for e in events] == list(range(1, len(events) + 1))
    assert sum(e["kind"] == "completed" for e in events) == 3


@pytest.mark.parametrize(
    "policy, terminal", [("pure", "failed"), ("keyed", "needs_reconciliation")]
)
def test_retry_budget(client: DurableClient, policy: str, terminal: str) -> None:
    rid = _start(client, [[{"name": "post", "policy": policy}]])
    keys: list[str] = []

    def fail(payload: str, prior: dict, key: str) -> None:
        keys.append(key)
        raise TimeoutError("private handler detail")

    with DurableWorker(
        client.db, client.workspace, "a", "ticket", "1", {"post": fail}
    ) as worker:
        for attempt in range(1, 4):
            assert worker.run_once()
            assert client.status(rid)["tasks"][0]["generation"] == attempt
            if attempt < 3:
                _due(client, rid)
        assert not worker.run_once()
    assert len(keys) == 3 and len(set(keys)) == 1
    assert client.status(rid)["state"] == terminal
    history = client.history(rid)
    assert sum(e["kind"] == "retry_scheduled" for e in history) == 2
    assert "private handler detail" not in str(history)


def test_stale_completion_cannot_overwrite_reclaimed_task(
    client: DurableClient,
) -> None:
    db, ws = client.db, client.workspace
    rid = _start(client, [[{"name": "post", "policy": "keyed"}]])
    registry = Registry(db, ws)
    token = registry.register("old", ["ticket@1"])
    try:
        claim = db.call("claim_task", ws, "old", token, "ticket@1", 30, '["post"]')
        with db._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.tasks SET lease_until=clock_timestamp() "
                "WHERE run_id=%s",
                (rid,),
            )
        handlers = {"post": lambda payload, prior, key: key}
        with DurableWorker(db, ws, "next", "ticket", "1", handlers) as worker:
            assert worker.run_once()
        before = client.history(rid)
        with pytest.raises(DurableError, match="STALE_LEASE"):
            db.call(
                "finish_task",
                ws,
                "old",
                token,
                claim["task_id"],
                claim["generation"],
                "success",
                '"late"',
            )
        assert client.history(rid) == before
        assert client.result(rid) == {"post": claim["effect_key"]}
    finally:
        registry.withdraw("old", token)


def test_approval_revocation_expiry_and_reconciliation(
    client: DurableClient, approver: DurableClient
) -> None:
    rid = _start(client, [[{"name": "post", "policy": "opaque", "approval": True}]])
    client.db.grant(client.db.user, client.workspace, "approver")
    calls: list[str] = []

    def uncertain(payload: str, prior: dict, key: str) -> None:
        calls.append(key)
        raise TimeoutError

    with DurableWorker(
        client.db, client.workspace, "a", "ticket", "1", {"post": uncertain}
    ) as worker:
        pending = client.status(rid)
        assert pending["state"] == "awaiting_approval"
        with pytest.raises(DurableError, match="FORBIDDEN"):
            client.approve(rid, pending["revision"], "self")
        assert not worker.run_once()
        assert client.status(rid) == pending

        approved = approver.approve(rid, pending["revision"], "checked")
        with pytest.raises(DurableError, match="STALE_REVISION"):
            approver.approve(rid, pending["revision"], "again")
        assert client.status(rid) == approved
        revoked = approver.revoke(rid, approved["revision"], "hold")
        assert revoked["state"] == "awaiting_approval"
        assert not worker.run_once()
        approver.approve(rid, revoked["revision"], "checked again")
        with client.db._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.runs SET approved_until=clock_timestamp() "
                "WHERE run_id=%s",
                (rid,),
            )
        assert not worker.run_once()
        expired = client.status(rid)
        assert expired["state"] == "awaiting_approval"
        assert not calls
        approver.approve(rid, expired["revision"], "renew")
        assert worker.run_once()
        paused = client.status(rid)
        assert paused["state"] == "needs_reconciliation"
        assert paused["tasks"][0]["state"] == "uncertain"
        assert not worker.run_once()
        with pytest.raises(DurableError, match="STALE_REVISION"):
            client.resolve(rid, expired["revision"], "stale", "wrong")
        assert client.status(rid) == paused
        client.resolve(rid, paused["revision"], "provider confirmed", "done")
        assert not worker.run_once()
    assert len(calls) == 1
    assert client.result(rid) == {"post": "done"}
    history = client.history(rid)
    assert [e["principal"] for e in history if e["kind"] == "approve"] == [
        approver.db.user
    ] * 3
    assert any(e["kind"] == "approval_expired" for e in history)
    assert [event["kind"] for event in history[-2:]] == ["resolve", "succeeded"]


def test_cancel_before_dispatch_fences_approval(
    client: DurableClient, approver: DurableClient
) -> None:
    rid = _start(client, [[{"name": "post", "policy": "keyed", "approval": True}]])
    revision = client.status(rid)["revision"]
    cancelled = client.cancel(rid, revision, "withdrawn")
    assert cancelled["state"] == "cancelled"
    with pytest.raises(DurableError, match="STALE_REVISION"):
        approver.approve(rid, revision, "late")
    with pytest.raises(DurableError, match="INVALID_TRANSITION"):
        approver.approve(rid, cancelled["revision"], "late")
    handlers = {"post": lambda payload, prior, key: key}
    with DurableWorker(
        client.db, client.workspace, "a", "ticket", "1", handlers
    ) as worker:
        assert not worker.run_once()
    assert client.status(rid) == cancelled


def test_cancel_inflight_effect_requires_resolution_without_advancing(
    client: DurableClient,
) -> None:
    rid = _start(
        client,
        [[{"name": "post", "policy": "keyed"}], [{"name": "next", "policy": "pure"}]],
    )

    def cancel_inflight(payload: str, prior: dict, key: str) -> str:
        client.cancel(rid, client.status(rid)["revision"], "stop")
        return "late"

    handlers = {"post": cancel_inflight, "next": cancel_inflight}
    with DurableWorker(
        client.db, client.workspace, "a", "ticket", "1", handlers
    ) as worker:
        with pytest.raises(DurableError, match="STALE_LEASE"):
            worker.run_once()
        paused = client.status(rid)
        assert paused["state"] == "needs_reconciliation"
        assert paused["cancellation"]
        assert not worker.run_once()
        resolved = client.resolve(rid, paused["revision"], "checked provider", "done")
        assert resolved["state"] == "cancelled"
        assert resolved["stage"] == 0
        assert not worker.run_once()


def test_keyed_retry_past_provider_window_stops(client: DurableClient) -> None:
    rid = _start(client, [[{"name": "post", "policy": "keyed"}]])
    calls: list[str] = []

    def timeout(payload: str, prior: dict, key: str) -> None:
        calls.append(key)
        raise TimeoutError

    with DurableWorker(
        client.db, client.workspace, "a", "ticket", "1", {"post": timeout}
    ) as worker:
        assert worker.run_once()
        with client.db._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.tasks SET "
                "started_at=clock_timestamp()-interval '6 minutes', "
                "available_at=clock_timestamp() WHERE run_id=%s",
                (rid,),
            )
        assert not worker.run_once()
        assert not worker.run_once()
    assert len(calls) == 1
    assert client.status(rid)["state"] == "needs_reconciliation"


def test_revoke_between_keyed_attempts_blocks_retry_until_reapproved(
    client: DurableClient, approver: DurableClient
) -> None:
    rid = _start(client, [[{"name": "post", "policy": "keyed", "approval": True}]])
    keys: list[str] = []

    def post(payload: str, prior: dict, key: str) -> str:
        keys.append(key)
        if len(keys) == 1:
            raise TimeoutError
        return "confirmed"

    approver.approve(rid, approver.status(rid)["revision"], "checked")
    with DurableWorker(
        client.db, client.workspace, "a", "ticket", "1", {"post": post}
    ) as worker:
        assert worker.run_once()
        pending = approver.status(rid)
        assert pending["tasks"][0]["state"] == "ready"
        revoked = approver.revoke(rid, pending["revision"], "pause retries")
        assert revoked["state"] == "awaiting_approval"
        _due(client, rid)
        assert not worker.run_once()
        assert len(keys) == 1
        approver.approve(rid, revoked["revision"], "verified safe to retry")
        assert worker.run_once()
    assert keys == [keys[0], keys[0]]
    assert client.result(rid) == {"post": "confirmed"}


@pytest.mark.parametrize("expiry", [True, False])
def test_terminal_failure_fences_siblings(client, expiry):
    rid = _start(client, [[{"name": name, "policy": "pure"} for name in "abc"]])
    db, ws = client.db, client.workspace
    token = Registry(db, ws).register("first", ["ticket@1"])
    owner = (ws, "first", token)
    for name in ("a", "b"):
        db.call("claim_task", *owner, "ticket@1", 30, f'["{name}"]')
    with db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.tasks SET generation=3,"
            "lease_until=CASE WHEN %s THEN now() ELSE lease_until END "
            "WHERE run_id=%s AND name='a' RETURNING task_id",
            (expiry, rid),
        )
        tid = cur.fetchone()[0]
    if expiry:
        assert db.call("claim_task", *owner, "ticket@1", 30, '["a"]') is None
    else:
        db.call("finish_task", *owner, tid, 3, "error", "null")
    status = client.status(rid)
    assert status["state"] == "failed"
    assert [t["state"] for t in status["tasks"]] == ["failed", "cancelled", "cancelled"]
    with pytest.raises(DurableError, match="STALE_LEASE"):
        db.call("renew_task", *owner, status["tasks"][1]["task_id"], 1, 30)
    event = client.history(rid)[-1]
    assert (event["agent_id"], event["action"], event["generation"]) == (
        "first",
        "a",
        3,
    )


def test_atomic_capacity_and_receipt_replay(client):
    steps = [[{"name": "post", "policy": "pure"}]]
    client.db.define(client.workspace, "ticket", "1", steps)
    with client.db._transaction() as cur:
        cur.execute("INSERT INTO maple_v1.capacity VALUES(%s,1)", (client.workspace,))

    def submit(key):
        try:
            return client.submit(key, "ticket", "1", {}, steps)
        except DurableError as exc:
            assert exc.code == "OVERLOADED"
            return None

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(submit, list("abcdefgh")))
    assert results.count(None) == 7
    (receipt,) = [r for r in results if r]
    key = "abcdefgh"[results.index(receipt)]
    assert submit(key) == receipt
    with pytest.raises(DurableError, match="IDEMPOTENCY_CONFLICT"):
        client.submit(key, "ticket", "1", 1, steps)
    client.cancel(receipt["run_id"], 2, "free capacity")
    assert submit("new") is not None


def test_approval_races_cancellation(client, approver):
    rid = _start(client, [[{"name": "post", "policy": "keyed", "approval": True}]])
    revision = client.status(rid)["revision"]
    start = Event()

    def decide(action):
        assert start.wait(3)
        try:
            return action(rid, revision, "race")["state"]
        except DurableError as error:
            return error.code

    with ThreadPoolExecutor(2) as pool:
        tasks = [
            pool.submit(decide, operation)
            for operation in (approver.approve, client.cancel)
        ]
        start.set()
        states = [task.result() for task in tasks]
    assert states in (["queued", "STALE_REVISION"], ["STALE_REVISION", "cancelled"])
    assert client.status(rid)["revision"] == revision + 1


def test_postgres_text_boundaries(client):
    steps = [[{"name": "post", "policy": "opaque"}]]
    client.db.define(client.workspace, "ticket", "1", steps)
    for bad in ("a\0b", "a\ud800"):
        with pytest.raises(DurableError, match="INVALID_KEY"):
            client.submit(bad, "ticket", "1", {}, steps)
        with pytest.raises(DurableError, match="INVALID_TEXT"):
            client.status(bad)
        with pytest.raises(DurableError, match="INVALID_JSON"):
            client.submit("safe", "ticket", "1", [bad], steps)
    rid = client.submit("safe", "ticket", "1", r"\u0000", steps)["run_id"]
    observed = []

    def attempt(payload, prior, key):
        observed.append(payload)
        raise TimeoutError

    with DurableWorker(
        client.db, client.workspace, "node", "ticket", "1", {"post": attempt}
    ) as worker:
        assert worker.run_once()
    assert observed == [r"\u0000"]
    assert "Do not retry" in client.status(rid)["next_action"]


def test_rollout_recovers_only_unfinished_branch(client):
    db, ws = client.db, client.workspace
    steps = [
        [{"name": "a", "policy": "pure"}, {"name": "b", "policy": "pure"}],
        [{"name": "join", "policy": "pure"}],
    ]
    rid = _start(client, steps)
    db.define(ws, "ticket", "2", steps)
    db.grant(db.user, ws, "worker", "ticket@2")
    v2 = client.submit("new", "ticket", "2", {}, steps)["run_id"]
    token = Registry(db, ws).register("lost", ["ticket@1"])
    lost = db.call("claim_task", ws, "lost", token, "ticket@1", 15, '["b"]')
    calls = []

    def handlers(version):
        def step(name):
            def run(payload, prior, key):
                calls.append((version, name))
                return prior if name == "join" else version + name

            return run

        return {name: step(name) for name in ("a", "b", "join")}

    with DurableWorker(db, ws, "old", "ticket", "1", handlers("1")) as first:
        assert first.run_once()
        assert not first.run_once()
    with db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.tasks SET lease_until=now() WHERE task_id=%s",
            (lost["task_id"],),
        )
    with DurableWorker(db, ws, "new", "ticket", "2", handlers("2")) as new:
        assert all(new.run_once() for _ in range(3))
        assert not new.run_once()
    assert client.result(v2) == {"join": {"a": "2a", "b": "2b"}}
    assert client.status(rid)["state"] == "running"
    with DurableWorker(db, ws, "replacement", "ticket", "1", handlers("1")) as recovery:
        assert recovery.run_once()
        assert recovery.run_once()
        assert not recovery.run_once()
    assert calls.count(("1", "a")) == 1
    assert client.result(rid) == {"join": {"a": "1a", "b": "1b"}}
