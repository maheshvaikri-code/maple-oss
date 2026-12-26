"""Synthetic invoice flow. No external payment or provider."""

import json
from dataclasses import replace

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import Guardrails, StagePolicy, WorkflowGuard
from maple.autonomy.workflow import WorkflowPause


def policy():
    return StagePolicy(
        json.dumps(
            {
                "schema": 1,
                "tenant": "acme",
                "revision": "v1",
                "stages": ["node.enter"],
                "rules": [
                    {
                        "id": "blocked",
                        "stage": "node.enter",
                        "target": "pay",
                        "effect": "deny",
                        "when": {"key": "payee", "op": "eq", "value": "blocked"},
                    },
                    {
                        "id": "large",
                        "stage": "node.enter",
                        "target": "pay",
                        "effect": "require_approval",
                        "when": {"key": "amount", "op": "gte", "value": 10000},
                    },
                ],
            }
        )
    )


@pytest.fixture
def invoice():
    receipts = []
    revision = ["v1"]
    guard = WorkflowGuard(
        Guardrails("acme", policy(), current_revision=lambda: revision[0])
    )
    definition = GraphDefinition(
        json.dumps(
            {
                "version": 1,
                "name": "invoice",
                "entry": "start",
                "state": {
                    "amount": "integer",
                    "payee": "string",
                    "supplier": "boolean",
                    "duplicate": "boolean",
                    "route": "string",
                },
                "inputs": ["amount", "payee"],
                "required_stages": ["node.enter"],
                "nodes": {
                    "start": {"fork": ["verify", "check"], "join": "decide"},
                    "verify": {"writes": ["supplier"]},
                    "check": {"writes": ["duplicate"]},
                    "decide": {
                        "writes": ["route"],
                        "select": "route",
                        "routes": {
                            "approve": "pay",
                            "reject": "__end__",
                            "review": "manual",
                        },
                    },
                    "manual": {"next": "pay"},
                    "pay": {"next": "__end__"},
                },
            }
        )
    )

    def route(ctx):
        if ctx.state["duplicate"] or ctx.state["amount"] <= 0:
            return {"route": "reject"}
        return {"route": "approve" if ctx.state["supplier"] else "review"}

    def manual(ctx):
        if ctx.resume_value != "verified":
            raise WorkflowPause({"reason": "supplier"})
        return {}

    def pay(ctx):
        receipts.append((ctx.state["payee"], ctx.state["amount"]))
        return {}

    workflow = definition.compile(
        {
            "start": lambda ctx: {},
            "verify": lambda ctx: {"supplier": ctx.state["payee"] != "unknown"},
            "check": lambda ctx: {"duplicate": ctx.state["payee"] == "duplicate"},
            "decide": route,
            "manual": manual,
            "pay": pay,
        },
        boundary=guard,
    )
    return workflow, guard, receipts, revision


@pytest.mark.parametrize(
    "payee,amount,status,paid",
    [
        ("vendor", 9999, "completed", True),
        ("vendor", -1, "completed", False),
        ("duplicate", 11000, "completed", False),
        ("blocked", 20000, "failed", False),
    ],
)
def test_routes(invoice, payee, amount, status, paid):
    workflow, _, receipts, _ = invoice
    run = workflow.run({"payee": payee, "amount": amount}).unwrap()
    assert run.status == status
    assert receipts == ([(payee, amount)] if paid else [])


def test_manual_then_payment(invoice):
    workflow, guard, receipts, _ = invoice
    run = workflow.run({"payee": "unknown", "amount": 10000}).unwrap()
    assert run.interrupt_payload == {"reason": "supplier"}
    paused = workflow.resume(run.run_id, resume_value="verified").unwrap()
    assert paused.status == "interrupted"
    assert "unknown" not in str(paused.interrupt_payload)
    assert receipts == []
    request = paused.interrupt_payload["request_id"]
    assert guard.approve(request, reviewer="finance")
    assert not guard.approve(request, reviewer="finance")
    assert workflow.resume(run.run_id).unwrap().status == "completed"
    assert receipts == [("unknown", 10000)]
    assert workflow.resume(run.run_id).is_err()


def test_amendment_requires_fresh_review(invoice):
    workflow, guard, receipts, _ = invoice
    run = workflow.run({"payee": "vendor", "amount": 12000}).unwrap()
    request = run.interrupt_payload["request_id"]
    assert guard.approve(request, reviewer="finance")
    store = workflow.checkpoint_store
    cp = store.load(run.run_id).unwrap()
    store.save(
        replace(cp, state=dict(cp.state, payee="changed")), expected_version=cp.version
    ).unwrap()
    paused = workflow.resume(run.run_id).unwrap()
    assert paused.status == "interrupted"
    assert receipts == []
    new = paused.interrupt_payload["request_id"]
    assert new != request
    assert guard.approve(new, reviewer="finance")
    assert workflow.resume(run.run_id).unwrap().status == "completed"
    assert receipts == [("changed", 12000)]


def test_recovery_and_revocation(invoice):
    workflow, guard, receipts, revision = invoice
    run = workflow.run({"payee": "vendor", "amount": 10000}).unwrap()
    store = workflow.checkpoint_store
    cp = store.load(run.run_id).unwrap()
    store.save(
        replace(cp, status="running", interrupt_payload=None),
        expected_version=cp.version,
    ).unwrap()
    paused = workflow.recover(run.run_id).unwrap()
    assert paused.status == "interrupted"
    assert guard.approve(paused.interrupt_payload["request_id"], reviewer="finance")
    revision[0] = "v2"
    assert workflow.resume(run.run_id).is_err()
    assert receipts == []


def test_parent_amendment_cannot_resume_stale_approved_subgraph():
    guard = WorkflowGuard(Guardrails("acme", policy()))
    calls = []
    common = {
        "version": 1,
        "state": {"amount": "integer", "payee": "string"},
        "inputs": ["amount", "payee"],
    }
    child = {
        **common,
        "name": "child",
        "entry": "pay",
        "nodes": {"pay": {"next": "__end__"}},
    }
    parent = {
        **common,
        "name": "parent",
        "entry": "review",
        "nodes": {"review": {"subgraph": child, "next": "__end__"}},
    }
    flow = GraphDefinition(json.dumps(parent)).compile(
        {"pay": lambda ctx: calls.append(ctx.state["amount"])}, boundary=guard
    )
    run = flow.run({"amount": 10000, "payee": "vendor"}).unwrap()
    assert guard.approve(
        run.interrupt_payload["payload"]["request_id"], reviewer="finance"
    )
    store = flow.checkpoint_store
    cp = store.load(run.run_id).unwrap()
    store.save(
        replace(cp, state=dict(cp.state, amount=12000)), expected_version=cp.version
    ).unwrap()
    result = flow.resume(run.run_id).unwrap()
    assert calls == []
    assert result.status == "failed"
    assert result.error["errorType"] == "BOUNDARY_DENIED"
