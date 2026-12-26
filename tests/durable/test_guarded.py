"""Exercise guarded visits on an isolated PostgreSQL authority (ADR 214)."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from threading import Barrier
from typing import Any, Callable
from unittest.mock import patch
from uuid import uuid4

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import StagePolicy
from maple.autonomy.workflow import END, NodeHandler, WorkflowContext
from maple.durable._guarded import GuardedPlan
from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry

pytestmark = pytest.mark.durable


@dataclass
class Lab:
    owner: Database
    plan: GuardedPlan
    client: Database
    reviewers: tuple[Database, Database]
    workers: list[tuple[Database, str, str]]

    def step(self, index: int, handlers: dict[str, NodeHandler]) -> str:
        db, agent, token = self.workers[index]
        return self.plan.step(db, "run", agent, token, handlers)

    def status(self) -> dict[str, Any]:
        return self.plan.status(self.owner, "run")

    def expire(self) -> None:
        with self.owner._transaction() as cur:
            cur.execute(
                "UPDATE maple_v1.guard_runs SET expires=clock_timestamp() "
                "WHERE workspace=%s AND rid='run' AND state='leased'",
                (self.plan.workspace,),
            )
            assert cur.rowcount == 1


@pytest.fixture(scope="module")
def owner(durable_db: Database) -> Database:
    with durable_db._transaction() as cur:
        for user in ("maple_guard_worker", "maple_guard_reviewer"):
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (user,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE ROLE "{user}" LOGIN')
    return durable_db


def _lab(
    owner: Database, amount: int, *, fork: bool = False, effect: bool = True
) -> Lab:
    ws = "guard-" + uuid4().hex
    nodes: dict[str, Any] = {"pay": {"next": END}}
    if fork:
        nodes.update(
            start={"fork": ["check", "verify"], "join": "route"},
            check={"writes": ["valid"]},
            verify={"writes": ["limit"]},
            route={
                "writes": ["choice"],
                "select": "choice",
                "routes": {"stop": END, "go": "pay"},
            },
        )
    graph = GraphDefinition(
        json.dumps(
            dict(
                version=1,
                name="invoice",
                entry="start" if fork else "pay",
                inputs=["amount"],
                state=dict(
                    amount="integer", limit="integer", valid="boolean", choice="string"
                ),
                nodes=nodes,
                required_stages=["node.enter"],
            )
        )
    )
    policy = StagePolicy(
        json.dumps(
            dict(
                schema=1,
                tenant=ws,
                revision="v1",
                stages=["node.enter"],
                rules=[
                    dict(
                        id="large",
                        stage="node.enter",
                        target="pay",
                        effect="require_approval",
                        when=dict(key="amount", op="gte", value=100),
                    )
                ],
            )
        )
    )
    plan = GuardedPlan(graph, policy, "v1", effects=("pay",) if effect else ())
    plan.define(owner)
    client = replace(owner, user="maple_test_client")
    reviewers = (
        replace(owner, user="maple_test_approver"),
        replace(owner, user="maple_guard_reviewer"),
    )
    owner.grant(owner.user, ws, "operator")
    owner.grant(client.user, ws, "submitter")
    for reviewer in reviewers:
        owner.grant(reviewer.user, ws, "approver")
    workers = []
    for user in ("maple_test_worker", "maple_guard_worker"):
        db = replace(owner, user=user)
        owner.grant(user, ws, "worker", plan.cap)
        token = Registry(db, ws).register(user, [plan.cap])
        workers.append((db, user, token))
    plan.submit(client, "run", {"amount": amount})
    return Lab(owner, plan, client, reviewers, workers)


def _race(action: Callable[[int], str]) -> list[str]:
    start = Barrier(2, timeout=5)

    def compete(index: int) -> str:
        start.wait()
        try:
            return action(index)
        except DurableError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        return sorted(pool.map(compete, [0, 1]))


def test_concurrent_review_and_resume_dispatch_once(owner: Database) -> None:
    lab = _lab(owner, 100)
    calls: list[str | None] = []
    handlers: dict[str, NodeHandler] = {
        "pay": lambda ctx: calls.append(ctx.execution_key)
    }
    assert lab.step(0, handlers) == "awaiting_approval"
    paused = lab.status()
    request = paused["request_id"]
    assert request and request not in str(paused["checkpoint"])
    assert calls == []
    owner.grant(lab.client.user, lab.plan.workspace, "approver")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        lab.plan.approve(lab.client, "run", request)
    with pytest.raises(DurableError, match="INVALID_APPROVAL"):
        lab.plan.approve(lab.reviewers[0], "run", str(uuid4()))
    assert lab.status() == paused

    def approve(index: int) -> str:
        lab.plan.approve(lab.reviewers[index], "run", request)
        return "ok"

    assert _race(approve) == ["INVALID_APPROVAL", "ok"]
    assert _race(lambda index: lab.step(index, handlers)) == ["NOT_READY", "completed"]
    status = lab.status()
    assert calls == ["run:0:pay"]
    assert status["state"] == "completed" and status["request_id"] is None
    events = [event["event"] for event in status["events"]]
    assert events.count("approve") == events.count("consume") == 1
    with pytest.raises(DurableError, match="INVALID_APPROVAL"):
        approve(0)


def test_expired_approval_requires_a_new_request(owner: Database) -> None:
    lab = _lab(owner, 101)
    calls: list[str] = []
    handlers: dict[str, NodeHandler] = {"pay": lambda ctx: calls.append(ctx.run_id)}
    assert lab.step(0, handlers) == "awaiting_approval"
    old = lab.status()["request_id"]
    lab.plan.approve(lab.reviewers[0], "run", old)
    with owner._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.guard_runs SET approved_until=clock_timestamp() "
            "WHERE workspace=%s AND rid='run' AND request_id=%s",
            (lab.plan.workspace, old),
        )
        assert cur.rowcount == 1
    assert lab.step(1, handlers) == "awaiting_approval"
    new = lab.status()["request_id"]
    assert new and old != new and calls == []
    with pytest.raises(DurableError, match="INVALID_APPROVAL"):
        lab.plan.approve(lab.reviewers[1], "run", old)
    lab.plan.approve(lab.reviewers[1], "run", new)
    assert lab.step(0, handlers) == "completed"
    assert calls == ["run"]


@pytest.mark.parametrize("amount", [0, 99])
def test_join_and_conditional_route_across_workers(
    owner: Database, amount: int
) -> None:
    lab = _lab(owner, amount, fork=True)
    calls: list[int] = []

    def route(ctx: WorkflowContext) -> dict[str, str]:
        allowed = ctx.state["valid"] and ctx.state["amount"] <= ctx.state["limit"]
        return {"choice": "go" if allowed else "stop"}

    handlers: dict[str, NodeHandler] = {
        "start": lambda ctx: None,
        "check": lambda ctx: {"valid": ctx.state["amount"] > 0},
        "verify": lambda ctx: {"limit": 99},
        "route": route,
        "pay": lambda ctx: calls.append(ctx.state["amount"]),
    }
    assert lab.step(0, handlers) == "ready"
    joined = lab.status()["checkpoint"]
    assert joined["next_node"] == "route"
    assert joined["state"] == {"amount": amount, "valid": amount > 0, "limit": 99}
    assert lab.step(1, handlers) == ("ready" if amount else "completed")
    assert not calls
    if amount:
        assert lab.step(0, handlers) == "completed"
    assert calls == ([amount] if amount else [])
    assert lab.status()["checkpoint"]["state"]["choice"] == ("go" if amount else "stop")


def test_branch_failure_discards_sibling_and_redacts_errors(owner: Database) -> None:
    lab = _lab(owner, 1, fork=True)
    calls: list[str] = []

    def fail(ctx: WorkflowContext) -> None:
        raise RuntimeError("private-diagnostic")

    handlers: dict[str, NodeHandler] = {
        "start": lambda ctx: None,
        "check": lambda ctx: {"valid": True},
        "verify": fail,
        "route": lambda ctx: calls.append("route"),
        "pay": lambda ctx: calls.append("pay"),
    }
    assert lab.step(0, handlers) == "failed"
    status = lab.status()
    assert status["checkpoint"]["state"] == {"amount": 1}
    assert "private-diagnostic" not in str(status)
    with pytest.raises(DurableError, match="NOT_READY"):
        lab.step(1, handlers)
    assert calls == []


def test_revocation_after_review_blocks_other_worker(owner: Database) -> None:
    lab = _lab(owner, 100)
    calls: list[str] = []
    handlers: dict[str, NodeHandler] = {"pay": lambda ctx: calls.append(ctx.run_id)}
    assert lab.step(0, handlers) == "awaiting_approval"
    lab.plan.approve(lab.reviewers[0], "run", lab.status()["request_id"])
    before = lab.status()
    with pytest.raises(DurableError, match="FORBIDDEN"):
        lab.plan.revoke(lab.client)
    lab.plan.revoke(owner)
    with pytest.raises(DurableError, match="POLICY_REVOKED"):
        lab.step(1, handlers)
    assert lab.status() == {**before, "active": False}
    assert calls == []


def test_evaluator_outage_denies_before_effect(owner: Database) -> None:
    lab = _lab(owner, 1)
    calls: list[str] = []
    with patch.object(
        StagePolicy, "evaluate", side_effect=TimeoutError("sensitive")
    ) as evaluate:
        assert lab.step(0, {"pay": lambda ctx: calls.append(ctx.run_id)}) == "failed"
        assert evaluate.called
    status = lab.status()
    assert not calls and status["intent"] is None
    assert "sensitive" not in str(status)


def test_late_pure_completion_cannot_overwrite_new_generation(owner: Database) -> None:
    lab = _lab(owner, 1, effect=False)
    published = []

    def late(ctx: WorkflowContext) -> None:
        lab.expire()
        published.append(lab.step(1, {"pay": lambda ctx: None}))

    with pytest.raises(DurableError, match="STALE_LEASE"):
        lab.step(0, {"pay": late})
    status = lab.status()
    assert published == ["completed"]
    assert status["generation"] == 2 and status["state"] == "completed"
    assert status["events"][-1]["actor"] == lab.workers[1][0].user


@pytest.mark.parametrize("recovery", ["failure", "sweep", "claim"])
def test_ambiguous_effect_never_retries(owner: Database, recovery: str) -> None:
    lab = _lab(owner, 1)
    calls: list[str | None] = []

    def pay(ctx: WorkflowContext) -> None:
        calls.append(lab.status()["intent"])
        if recovery != "failure":
            lab.expire()
        else:
            raise RuntimeError("private-diagnostic")

    if recovery != "failure":
        with pytest.raises(DurableError, match="STALE_LEASE"):
            lab.step(0, {"pay": pay})
        if recovery == "sweep":
            lab.plan.sweep(owner, "run")
        else:
            assert lab.step(1, {"pay": pay}) == "needs_reconciliation"
    else:
        assert lab.step(0, {"pay": pay}) == "needs_reconciliation"
    status = lab.status()
    assert status["state"] == "needs_reconciliation"
    assert status["intent"] == "run:0:pay"
    assert "private-diagnostic" not in str(status)
    with pytest.raises(DurableError, match="NOT_READY"):
        lab.step(1, {"pay": pay})
    with pytest.raises(DurableError, match="FORBIDDEN"):
        lab.plan.resolve(lab.client, "run", "case-42")
    lab.plan.resolve(owner, "run", "case-42")
    resolved = lab.status()
    assert resolved["state"] == "resolved"
    assert resolved["events"][-1]["evidence"] == "case-42"
    with pytest.raises(DurableError, match="NOT_READY"):
        lab.step(1, {"pay": pay})
    assert calls == ["run:0:pay"]


def test_worker_withdrawal_blocks_inflight_publication(owner: Database) -> None:
    lab = _lab(owner, 1, effect=False)
    db, agent, token = lab.workers[0]

    def withdraw(ctx: WorkflowContext) -> None:
        Registry(db, lab.plan.workspace).withdraw(agent, token)

    with pytest.raises(DurableError, match="STALE_AGENT"):
        lab.step(0, {"pay": withdraw})
    assert lab.status()["checkpoint"] is None
    lab.expire()
    assert lab.step(1, {"pay": lambda ctx: None}) == "completed"


def test_revocation_in_handler_preserves_intent_without_publication(
    owner: Database,
) -> None:
    lab = _lab(owner, 1)

    def retire(ctx: WorkflowContext) -> None:
        lab.plan.revoke(owner)

    with pytest.raises(DurableError, match="POLICY_REVOKED"):
        lab.step(0, {"pay": retire})
    status = lab.status()
    assert status["checkpoint"] is None and status["intent"] == "run:0:pay"
    lab.expire()
    lab.plan.sweep(owner, "run")
    assert lab.status()["state"] == "needs_reconciliation"


def test_removed_reviewer_cannot_authorize_dispatch(owner: Database) -> None:
    lab = _lab(owner, 100)
    calls = []
    handlers = {"pay": lambda ctx: calls.append(ctx.execution_key)}
    assert lab.step(0, handlers) == "awaiting_approval"
    old = lab.status()["request_id"]
    lab.plan.approve(lab.reviewers[0], "run", old)
    with owner._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.grants SET role_name='retired' "
            "WHERE workspace=%s AND principal=%s AND role_name='approver'",
            (lab.plan.workspace, lab.reviewers[0].user),
        )
        assert cur.rowcount == 1
    assert lab.step(1, handlers) == "awaiting_approval"
    assert not calls
    fresh = lab.status()["request_id"]
    assert fresh != old
    lab.plan.approve(lab.reviewers[1], "run", fresh)
    assert lab.step(0, handlers) == "completed"
    assert len(calls) == 1


def test_review_under_modification_fails_closed_without_waiting(owner: Database) -> None:
    lab = _lab(owner, 100)
    calls: list[str] = []
    handlers: dict[str, NodeHandler] = {"pay": lambda ctx: calls.append(ctx.run_id)}
    assert lab.step(0, handlers) == "awaiting_approval"
    reviewer = lab.reviewers[0]
    lab.plan.approve(reviewer, "run", lab.status()["request_id"])
    with owner._transaction() as cur:
        cur.execute(
            "SELECT 1 FROM maple_v1.grants WHERE workspace=%s AND principal=%s "
            "AND role_name='approver' FOR UPDATE",
            (lab.plan.workspace, reviewer.user),
        )
        assert cur.fetchone()
        assert lab.step(1, handlers) == "awaiting_approval"
    assert not calls
