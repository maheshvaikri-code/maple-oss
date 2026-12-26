"""Verify that guard review survives complete loss of worker process memory."""

from __future__ import annotations

import json
import multiprocessing
from dataclasses import replace
from multiprocessing.queues import Queue
from multiprocessing.synchronize import Barrier
from typing import List, Optional, Tuple
from uuid import uuid4

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import StagePolicy
from maple.autonomy.workflow import WorkflowContext
from maple.durable._guarded import GuardedPlan
from maple.durable.db import Database, DurableError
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


_Result = Tuple[str, List[Tuple[Optional[str], int]]]


def _step(workspace: str, agent: str, start: Barrier, results: Queue[_Result]) -> None:
    worker = replace(Database.from_env(), user="maple_test_worker")
    plan = _plan(workspace)
    token = Registry(worker, workspace).register(agent, [plan.cap])
    calls: list[tuple[str | None, int]] = []

    def pay(ctx: WorkflowContext) -> dict[str, str]:
        calls.append((ctx.execution_key, ctx.state["amount"]))
        return {"receipt": "synthetic"}

    start.wait(timeout=15)
    try:
        state = plan.step(worker, "trial", agent, token, {"pay": pay})
    except DurableError as exc:
        if exc.code != "NOT_READY":
            raise
        state = exc.code
    results.put((state, calls))


def _run_workers(workspace: str, *agents: str) -> list[_Result]:
    context = multiprocessing.get_context("spawn")
    start = context.Barrier(len(agents))
    results: Queue[_Result] = context.Queue(maxsize=len(agents))
    processes = []
    try:
        for agent in agents:
            process = context.Process(
                target=_step, args=(workspace, agent, start, results)
            )
            process.start()
            processes.append(process)
        for process in processes:
            process.join(timeout=30)
            assert process.exitcode == 0
        return sorted(results.get(timeout=5) for _ in agents)
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
            process.close()
        results.close()


@pytest.mark.durable
@pytest.mark.parametrize(
    "agents", [("second",), ("second", "third")], ids=["resume", "race"]
)
def test_new_process_can_consume_persistent_review(
    durable_db: Database, agents: tuple[str, ...]
) -> None:
    ws = "review-" + uuid4().hex
    plan = _plan(ws)
    plan.define(durable_db)
    client = replace(durable_db, user="maple_test_client")
    approver = replace(durable_db, user="maple_test_approver")
    durable_db.grant(client.user, ws, "submitter")
    durable_db.grant(approver.user, ws, "approver")
    durable_db.grant("maple_test_worker", ws, "worker", plan.cap)
    plan.submit(client, "trial", {"amount": 10000})
    assert _run_workers(ws, "first") == [("awaiting_approval", [])]
    paused = plan.status(client, "trial")
    assert paused["state"] == "awaiting_approval"
    plan.approve(approver, "trial", paused["request_id"])

    results = _run_workers(ws, *agents)
    assert results == [("NOT_READY", [])] * (len(agents) - 1) + [
        ("completed", [("trial:0:pay", 10000)])
    ]
    status = plan.status(client, "trial")
    assert status["state"] == "completed" and status["request_id"] is None
    assert status["checkpoint"]["state"]["receipt"] == "synthetic"
    events = [row["event"] for row in status["events"]]
    assert (
        events.count("approve")
        == events.count("consume")
        == events.count("completed")
        == 1
    )
