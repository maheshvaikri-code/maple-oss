"""Verify that guard review survives complete loss of worker process memory."""

from __future__ import annotations

import json
import multiprocessing
from dataclasses import replace
from uuid import uuid4

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import StagePolicy
from maple.durable._guarded import GuardedPlan
from maple.durable.db import Database
from maple.durable.registry import Registry


def _plan(workspace: str) -> GuardedPlan:
    definition = GraphDefinition(
        json.dumps(
            {
                "version": 1,
                "name": "invoice",
                "entry": "pay",
                "inputs": ["amount"],
                "state": {"amount": "integer", "receipt": "string"},
                "required_stages": ["node.enter"],
                "nodes": {"pay": {"writes": ["receipt"], "next": "__end__"}},
            }
        )
    )
    policy = StagePolicy(
        json.dumps(
            {
                "schema": 1,
                "tenant": workspace,
                "revision": "v1",
                "stages": ["node.enter"],
                "rules": [
                    {
                        "stage": "node.enter",
                        "target": "pay",
                        "effect": "require_approval",
                        "id": "large",
                        "when": {"key": "amount", "op": "gte", "value": 10000},
                    }
                ],
            }
        )
    )
    return GuardedPlan(definition, policy, "v1", effects=("pay",))


def _step(workspace: str, agent: str, expected: str) -> None:
    worker = replace(Database.from_env(), user="maple_test_worker")
    plan = _plan(workspace)
    token = Registry(worker, workspace).register(agent, [plan.cap])
    calls = []

    def pay(ctx):
        calls.append(ctx.state["amount"])
        return {"receipt": "synthetic"}

    assert plan.step(worker, "trial", agent, token, {"pay": pay}) == expected
    assert calls == ([10000] if expected == "completed" else [])


@pytest.mark.durable
def test_new_process_can_consume_persistent_review(durable_db):
    ws = "review-" + uuid4().hex
    plan = _plan(ws)
    plan.define(durable_db)
    client = replace(durable_db, user="maple_test_client")
    approver = replace(durable_db, user="maple_test_approver")
    durable_db.grant(client.user, ws, "submitter")
    durable_db.grant(approver.user, ws, "approver")
    durable_db.grant("maple_test_worker", ws, "worker", plan.cap)
    plan.submit(client, "trial", {"amount": 10000})
    context = multiprocessing.get_context("spawn")
    for agent, state in [("first", "awaiting_approval"), ("second", "completed")]:
        process = context.Process(target=_step, args=(ws, agent, state))
        process.start()
        try:
            process.join(timeout=30)
            assert process.exitcode == 0
        finally:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
            process.close()
        status = plan.status(client, "trial")
        assert status["state"] == state
        if state == "awaiting_approval":
            plan.approve(approver, "trial", status["request_id"])
    assert status["checkpoint"]["state"]["receipt"] == "synthetic"
    assert [row["event"] for row in status["events"]].count("consume") == 1
