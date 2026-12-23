"""Registration and task leases have independent lifetimes."""

from dataclasses import replace
from typing import Tuple
from uuid import uuid4

import pytest

from maple.durable import Database, DurableClient, DurableError, Registry

pytestmark = pytest.mark.durable


_ActiveLease = Tuple[Registry, DurableClient, str, str, str, int]
_CLAIM = ("echo@1", 300, '["echo"]')


@pytest.fixture
def active_lease(durable_db: Database) -> _ActiveLease:
    ws = f"life-{uuid4().hex}"
    worker = replace(durable_db, user="maple_test_worker")
    reader = replace(durable_db, user="maple_test_client")
    durable_db.grant(reader.user, ws, "submitter")
    durable_db.grant(worker.user, ws, "worker", "echo@1")
    durable_db.grant(worker.user, ws, "worker", "echo@2")
    plan = [[{"name": "echo", "policy": "pure"}]]
    durable_db.define(ws, "echo", "1", plan)
    client = DurableClient(reader, ws)
    rid = client.submit("key", "echo", "1", {}, plan)["run_id"]
    observer = Registry(reader, ws)
    registry = Registry(worker, ws)
    old = registry.register("node", ["echo@1", "echo@2"])
    assert observer.discover("echo@1") == [
        {"agent_id": "node", "capabilities": ["echo@1", "echo@2"]}
    ]
    task = worker.call("claim_task", ws, "node", old, *_CLAIM)
    return registry, client, rid, old, task["task_id"], task["generation"]


def _assert_lease_refused(
    registry: Registry, token: str, task_id: str, generation: int, refusal: str
) -> None:
    args = (registry.workspace, "node", token, task_id, generation)
    with pytest.raises(DurableError, match=refusal):
        registry.db.call("renew_task", *args, 60)
    with pytest.raises(DurableError, match=refusal):
        registry.db.call("finish_task", *args, "success", '"stale"')


def test_revocation_removes_only_revoked_capability_and_fences_lease(
    durable_db: Database, active_lease: _ActiveLease
) -> None:
    registry, client, rid, old, tid, generation = active_lease
    ws, worker = registry.workspace, registry.db
    observer = Registry(client.db, ws)
    before = client.status(rid)
    events = client.history(rid)
    # Rotate one grant without deleting the fixture row.
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.grants SET capability='echo@3' "
            "WHERE workspace=%s AND principal=%s AND role_name='worker' "
            "AND capability='echo@1'",
            (ws, worker.user),
        )
    assert observer.discover("echo@1") == []
    assert observer.discover("echo@2") == [
        {"agent_id": "node", "capabilities": ["echo@2"]}
    ]
    with pytest.raises(DurableError, match="FORBIDDEN"):
        registry.discover("echo@1")
    with pytest.raises(DurableError, match="STALE_AGENT"):
        registry.renew("node", old)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        worker.call("claim_task", ws, "node", old, *_CLAIM)
    _assert_lease_refused(registry, old, tid, generation, "FORBIDDEN")
    assert client.status(rid) == before
    assert client.history(rid) == events


@pytest.mark.parametrize("loss", ["expiry", "withdrawal"])
def test_reregistered_worker_must_wait_for_lease_recovery(
    durable_db: Database, active_lease: _ActiveLease, loss: str
) -> None:
    registry, client, rid, old, tid, generation = active_lease
    ws, worker = registry.workspace, registry.db
    observer = Registry(client.db, ws)
    before = client.status(rid)
    events = client.history(rid)
    if loss == "expiry":
        with durable_db._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.agents SET expires_at=clock_timestamp() "
                "WHERE workspace=%s AND agent_id='node'",
                (ws,),
            )
    else:
        registry.withdraw("node", old)

    assert observer.discover("echo@1") == []
    with pytest.raises(DurableError, match="STALE_AGENT"):
        registry.renew("node", old)
    with pytest.raises(DurableError, match="STALE_AGENT"):
        worker.call("claim_task", ws, "node", old, *_CLAIM)
    _assert_lease_refused(registry, old, tid, generation, "STALE_AGENT")
    # Reuse the same login and ID to isolate the incarnation fence.
    new = registry.register("node", ["echo@1"])
    assert new != old
    assert observer.discover("echo@2") == []
    assert worker.call("claim_task", ws, "node", new, *_CLAIM) is None
    _assert_lease_refused(registry, new, tid, generation, "STALE_LEASE")
    assert client.status(rid) == before
    assert client.history(rid) == events

    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.tasks SET lease_until=clock_timestamp() WHERE task_id=%s",
            (tid,),
        )
    recovered = worker.call("claim_task", ws, "node", new, *_CLAIM)
    assert recovered["task_id"] == tid
    assert recovered["generation"] == generation + 1
    worker.call(
        "finish_task",
        ws,
        "node",
        new,
        recovered["task_id"],
        recovered["generation"],
        "success",
        '"recovered"',
    )
    assert client.result(rid) == {"echo": "recovered"}
