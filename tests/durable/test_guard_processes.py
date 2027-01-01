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


def _loss_plan(workspace: str, effect: bool) -> GuardedPlan:
    original = _plan(workspace)
    return GuardedPlan(
        original.graph, original.policy, "loss", effects=("pay",) if effect else ()
    )


def _lose_worker(workspace: str, effect: bool) -> None:
    import os

    worker = replace(Database.from_env(), user="maple_test_worker")
    plan = _loss_plan(workspace, effect)
    token = Registry(worker, workspace).register("lost", [plan.cap])

    def stop(context: WorkflowContext) -> dict[str, str]:
        assert context.execution_key == "loss:0:pay"
        os._exit(73)

    plan.step(worker, "loss", "lost", token, {"pay": stop}, ttl=1)


@pytest.mark.durable
@pytest.mark.parametrize("effect", [False, True], ids=["pure", "uncertain"])
def test_worker_loss_after_dispatch(durable_db: Database, effect: bool) -> None:
    """Only a repeatable task can be reclaimed after a crash inside the handler."""
    workspace = "loss-" + uuid4().hex
    plan = _loss_plan(workspace, effect)
    plan.define(durable_db)
    client = replace(durable_db, user="maple_test_client")
    worker = replace(durable_db, user="maple_test_worker")
    durable_db.grant(client.user, workspace, "submitter")
    durable_db.grant(worker.user, workspace, "worker", plan.cap)
    plan.submit(client, "loss", {"amount": 42})
    process = multiprocessing.get_context("spawn").Process(
        target=_lose_worker, args=(workspace, effect)
    )
    process.start()
    try:
        process.join(timeout=20)
        assert process.exitcode == 73
    finally:
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)
        process.close()
    # Wait against the database clock, with no changes to lease rows.
    with durable_db._transaction() as cur:
        cur.execute(
            "SELECT pg_sleep(GREATEST(0, EXTRACT(EPOCH FROM "
            "(expires-clock_timestamp())))) FROM maple_v1.guard_runs "
            "WHERE workspace=%s AND rid='loss'",
            (workspace,),
        )
    calls = []
    token = Registry(worker, workspace).register("replacement", [plan.cap])

    def pay(ctx: WorkflowContext) -> dict[str, str]:
        calls.append(ctx.execution_key)
        return {"receipt": "recovered"}

    status = plan.step(worker, "loss", "replacement", token, {"pay": pay})
    assert status == ("needs_reconciliation" if effect else "completed")
    assert plan.status(client, "loss")["state"] == status
    assert calls == ([] if effect else ["loss:0:pay"])
