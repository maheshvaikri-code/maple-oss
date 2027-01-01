"""Exercise the opt-in graph worker with separate local PostgreSQL identities."""

from __future__ import annotations

import multiprocessing
from dataclasses import replace
from multiprocessing.synchronize import Barrier
from threading import Event
from typing import Any
from uuid import uuid4

import pytest

from maple.autonomy.workflow import WorkflowContext
from maple.durable.db import Database, DurableError
from maple.durable.graph_runtime import (
    Deployment,
    grant_observer,
    install_dispatch,
    serve,
)
from maple.durable.registry import Registry


def _document() -> dict[str, Any]:
    return {
        "graph": {
            "version": 1,
            "name": "invoice",
            "entry": "check",
            "inputs": ["amount"],
            "state": {"amount": "integer"},
            "required_stages": ["node.enter"],
            "nodes": {"check": {"next": "pay"}, "pay": {"next": "__end__"}},
        },
        "policy": {
            "schema": 1,
            "tenant": "studio",
            "revision": "v1",
            "stages": ["node.enter"],
            "rules": [
                {
                    "id": "large",
                    "stage": "node.enter",
                    "target": "pay",
                    "effect": "require_approval",
                    "when": {"key": "amount", "op": "gte", "value": 10000},
                }
            ],
        },
        "effects": ["pay"],
        "positions": {"check": [0, 1]},
    }


def _deployment(ws: str) -> Deployment:
    return Deployment(_document(), ws, "r1", "image:123")


def test_deployment_is_detached_and_revision_bound() -> None:
    source = _document()
    deployment = Deployment(source, "lab", "r1", "image:123")
    assert source["policy"]["tenant"] == "studio"
    source["positions"].clear()
    assert Deployment(source, "lab", "r1", "image:123").plan == deployment.plan
    source["effects"].clear()
    deployment.document["policy"].clear()
    assert deployment.document["positions"] == {"check": [0, 1]}
    assert (
        deployment.document["policy"]["tenant"]
        == deployment.plan.policy.tenant
        == "lab"
    )
    assert deployment.plan.effects == {"pay"}
    assert deployment.capability == "invoice@r1"
    assert (
        deployment.plan.fingerprint
        != Deployment(_document(), "lab", "r1", "image:124").plan.fingerprint
    )


def test_refuses_foreign_tenant_and_code_before_io() -> None:
    for workspace, version, implementation in [
        ("../lab", "r1", "ok"),
        ("lab", "r@1", "ok"),
        ("lab", "r1", "../run"),
    ]:
        with pytest.raises(DurableError, match="INVALID_PLAN"):
            Deployment(_document(), workspace, version, implementation)
    for field, value in [
        ("effects", ["pay", "pay"]),
        ("positions", {"pay": [1, -1]}),
        ("policy", dict(_document()["policy"], tenant="lab")),
        ("graph", dict(_document()["graph"], handler="untrusted.py")),
        ("graph", dict(_document()["graph"], inputs=("amount",))),
    ]:
        with pytest.raises(DurableError, match="INVALID_PLAN"):
            Deployment({**_document(), field: value}, "lab", "r1", "ok")


def _noop(ctx: WorkflowContext) -> None:
    return None


def test_invalid_worker_fails_before_registration() -> None:
    db = Database("unconfigured", "lab")
    deployment = _deployment("lab")
    stop = Event()
    handlers = {"check": _noop, "pay": _noop}
    for invalid in [{"check": _noop}, {**handlers, "extra": _noop}]:
        with pytest.raises(DurableError, match="INVALID_HANDLERS"):
            serve(db, deployment, "a", invalid, stop)
    invalid_options: list[dict[str, Any]] = [
        {"lease": True},
        {"lease": 301},
        {"interval": float("nan")},
        {"max_steps": 0},
    ]
    for options in invalid_options:
        with pytest.raises(DurableError, match="INVALID_WORKER"):
            serve(db, deployment, "a", handlers, stop, **options)
    stop.set()
    assert serve(db, deployment, "a", handlers, stop) == 0


@pytest.fixture
def deployed(durable_db: Database) -> tuple[Deployment, Database, Database]:
    ws = "dispatch-" + uuid4().hex
    deployment = _deployment(ws)
    install_dispatch(durable_db)
    deployment.define(durable_db)
    worker = replace(durable_db, user="maple_test_worker")
    client = replace(durable_db, user="maple_test_client")
    durable_db.grant(worker.user, ws, "worker", deployment.capability)
    durable_db.grant(client.user, ws, "submitter")
    return deployment, worker, client


@pytest.mark.durable
def test_poll_authority_and_version_conflict(
    durable_db: Database, deployed: tuple[Deployment, Database, Database]
) -> None:
    deployment, worker, client = deployed
    ws = deployment.workspace
    plan = deployment.plan
    install_dispatch(durable_db)
    deployment.define(durable_db)
    with pytest.raises(DurableError, match="UNTRUSTED_SCHEMA"):
        install_dispatch(client)
    other = Deployment(_document(), ws, "r1", "image:124")
    with pytest.raises(DurableError, match="VERSION_CONFLICT"):
        other.define(durable_db)
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        serve(
            worker,
            other,
            "mismatch",
            {"check": _noop, "pay": _noop},
            Event(),
            max_steps=1,
        )
    plan.submit(client, "secret", {"amount": 3})
    token = Registry(worker, ws).register("poll", [plan.cap])
    args = ("guard_poll", ws, plan.cap, plan.fingerprint, "poll")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        client.call(*args, token)
    with pytest.raises(DurableError, match="STALE_AGENT"):
        worker.call(*args, "stale")
    assert worker.call(*args, token) == "secret"
    with durable_db._transaction() as cur:
        cur.execute(
            "DELETE FROM maple_v1.grants WHERE workspace=%s AND principal=%s",
            (ws, worker.user),
        )
    with pytest.raises(DurableError, match="FORBIDDEN"):
        worker.call(*args, token)
    assert plan.status(client, "secret")["generation"] == 0


def _race(ws: str, agent: str, start: Barrier) -> None:
    worker = replace(Database.from_env(), user="maple_test_worker")
    start.wait(timeout=15)
    assert (
        serve(
            worker,
            _deployment(ws),
            agent,
            {"check": _noop, "pay": _noop},
            Event(),
            interval=0.01,
            max_steps=1,
        )
        == 1
    )


@pytest.mark.durable
def test_spawned_workers_fairness_approval_and_restart(
    durable_db: Database, deployed: tuple[Deployment, Database, Database]
) -> None:
    deployment, worker, client = deployed
    plan = deployment.plan
    for rid in ("a", "b"):
        plan.submit(client, rid, {"amount": 10000})
    ctx = multiprocessing.get_context("spawn")
    start = ctx.Barrier(2)
    processes = []
    try:
        for agent in ("first", "second"):
            process = ctx.Process(target=_race, args=(plan.workspace, agent, start))
            process.start()
            processes.append(process)
        for process in processes:
            process.join(timeout=20)
            assert process.exitcode == 0
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
            process.close()
    assert Registry(client, plan.workspace).discover(plan.cap) == []
    assert [plan.status(client, rid)["generation"] for rid in ("a", "b")] == [1, 1]
    handlers = {"check": _noop, "pay": _noop}
    assert serve(worker, deployment, "third", handlers, Event(), max_steps=2) == 2
    paused = plan.status(client, "a")
    assert paused["state"] == "awaiting_approval"
    approver = replace(durable_db, user="maple_test_approver")
    durable_db.grant(approver.user, plan.workspace, "approver")
    plan.approve(approver, "a", paused["request_id"])
    assert serve(worker, deployment, "third", handlers, Event(), max_steps=1) == 1
    assert plan.status(client, "a")["state"] == "completed"
    assert plan.status(client, "b")["state"] == "awaiting_approval"


@pytest.mark.durable
def test_expired_claim_and_uncertain_dispatch(
    durable_db: Database, deployed: tuple[Deployment, Database, Database]
) -> None:
    deployment, worker, client = deployed
    plan = deployment.plan
    agent = "lost"
    token = Registry(worker, plan.workspace).register(agent, [plan.cap])
    for rid in ("pure", "effect"):
        plan.submit(client, rid, {"amount": 1})
        if rid == "effect":
            assert (
                plan.step(worker, rid, agent, token, {"check": _noop, "pay": _noop})
                == "ready"
            )
        claim = plan._call(worker, rid, "claim", agent=agent, token=token, ttl=1)
        if rid == "effect":
            assert plan._call(
                worker,
                rid,
                "dispatch",
                agent=agent,
                token=token,
                generation=claim["generation"],
                intent="effect:1:pay",
            )
    with durable_db._transaction() as cur:
        cur.execute(
            "SELECT pg_sleep(GREATEST(0, EXTRACT(EPOCH FROM "
            "(max(expires)-clock_timestamp())))) FROM maple_v1.guard_runs "
            "WHERE workspace=%s",
            (plan.workspace,),
        )
    calls = []

    def record(ctx: WorkflowContext) -> None:
        calls.append(ctx.execution_key)

    assert (
        serve(
            worker,
            deployment,
            "recovery",
            {"check": record, "pay": record},
            Event(),
            max_steps=3,
        )
        == 3
    )
    assert calls == ["pure:0:check", "pure:1:pay"]
    assert plan.status(client, "pure")["state"] == "completed"
    assert plan.status(client, "effect")["state"] == "needs_reconciliation"


@pytest.mark.durable
def test_observer_cannot_decide_or_poll(
    durable_db: Database, deployed: tuple[Deployment, Database, Database]
) -> None:
    deployment, worker, client = deployed
    plan = deployment.plan
    observer = replace(durable_db, user="graph_observer_" + uuid4().hex)
    with durable_db._transaction() as cur:
        cur.execute(f'CREATE ROLE "{observer.user}" LOGIN')
    grant_observer(durable_db, observer.user, deployment)
    grant_observer(durable_db, observer.user, deployment)
    assert observer.call("allowed", plan.workspace, "graph_observer", plan.cap)
    plan.submit(client, "order", {"amount": 10000})
    args = ("graph_progress", plan.workspace, plan.cap, plan.fingerprint, "order")
    assert observer.call(*args)["checkpoint"] == {}
    with pytest.raises(DurableError, match="FORBIDDEN"):
        client.call(*args)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        observer.call(
            "graph_progress", plan.workspace, "other@r1", plan.fingerprint, "order"
        )
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        observer.call("graph_progress", plan.workspace, plan.cap, "bad", "order")
    serve(worker, deployment, "a", {"check": _noop, "pay": _noop}, Event(), max_steps=2)
    progress = observer.call(*args)
    assert set(progress) == {"state", "generation", "active", "events", "checkpoint"}
    assert progress["checkpoint"] == {"completed_nodes": ["check"], "next_node": "pay"}
    assert progress["events"] and all(
        set(e) == {"seq", "generation", "recorded", "event"} for e in progress["events"]
    )
    assert progress["state"] == "awaiting_approval"
    with pytest.raises(DurableError, match="FORBIDDEN"):
        plan.approve(observer, "order", plan.status(client, "order")["request_id"])
    with pytest.raises(DurableError, match="FORBIDDEN"):
        plan.status(observer, "order")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        observer.call(
            "guard_poll", plan.workspace, plan.cap, plan.fingerprint, "a", "token"
        )
    durable_db.grant(durable_db.user, plan.workspace, "operator")
    plan.revoke(durable_db)
    assert observer.call(*args)["active"] is False
    with pytest.raises(DurableError, match="POLICY_REVOKED"):
        serve(
            worker,
            deployment,
            "a",
            {"check": _noop, "pay": _noop},
            Event(),
            max_steps=1,
        )


@pytest.mark.durable
def test_idle_worker_stops_on_grant_loss(
    durable_db: Database, deployed: tuple[Deployment, Database, Database]
) -> None:
    deployment, worker, client = deployed
    plan = deployment.plan

    class RevokeOnWait:
        def is_set(self) -> bool:
            return False

        def wait(self, timeout: float) -> None:
            assert timeout == 0.25
            with durable_db._transaction() as cur:
                cur.execute(
                    "DELETE FROM maple_v1.grants WHERE workspace=%s AND principal=%s",
                    (plan.workspace, worker.user),
                )
            plan.submit(client, "late", {"amount": 10})

    with pytest.raises(DurableError, match="FORBIDDEN"):
        serve(
            worker,
            deployment,
            "idle",
            {"check": _noop, "pay": _noop},
            RevokeOnWait(),
            interval=0.25,
            max_steps=1,
        )
    assert plan.status(client, "late")["generation"] == 0
