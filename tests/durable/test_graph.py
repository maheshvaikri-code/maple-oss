"""Static workflow admission and recovery against an isolated authority."""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from maple.autonomy.replay import InMemoryExecutionJournal
from maple.autonomy.workflow import HistoryCheckpointStore, RetryPolicy, Workflow
from maple.durable._graph import compile_graph, pure_node
from maple.durable.client import DurableClient
from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry


def _graph(*branches: str, max_steps: int = 3) -> Workflow:
    graph = Workflow("report", max_steps=max_steps, max_parallel_branches=32)
    for name in ("read", "split", *branches, "join"):
        graph.add_node(name, pure_node).unwrap()
    graph.set_entry_point("read").unwrap()
    graph.add_edge("read", "split").unwrap()
    graph.add_fan_out("split", branches, "join").unwrap()
    return graph


def test_direct_chain_stage_limit() -> None:
    graph = Workflow("linear")
    graph.set_entry_point("n0").unwrap()
    for index in range(64):
        graph.add_node(f"n{index}", pure_node).unwrap()
        if index:
            graph.add_edge(f"n{index-1}", f"n{index}").unwrap()
    assert compile_graph(graph, "v1").stages == tuple((f"n{i}",) for i in range(64))
    graph.add_node("extra", pure_node).unwrap()
    graph.add_edge("n63", "extra").unwrap()
    graph.add_edge("extra", None).unwrap()
    with pytest.raises(DurableError, match="INVALID_PLAN"):
        compile_graph(graph, "v1")


def test_graph_snapshot_and_branch_limit() -> None:
    branches = tuple(f"x{i}" for i in range(16))
    graph = _graph(*branches)
    plan = compile_graph(graph, "v1")
    graph.add_edge("join", "read").unwrap()
    plan.steps()[0][0]["policy"] = "opaque"
    assert plan.steps()[0] == [{"name": "read", "policy": "pure"}]
    assert plan.stages == (("read",), ("split",), branches, ("join",))
    with pytest.raises(DurableError, match="INVALID_PLAN"):
        compile_graph(_graph(*branches, "extra"), "v1")
    with pytest.raises(DurableError, match="INVALID_WORKFLOW"):
        compile_graph(_graph("x"), "bad:version")


@pytest.mark.parametrize(
    "case",
    [
        "cycle",
        "conditional",
        "retry",
        "missing",
        "nested",
        "child",
        "handler",
        "limit",
        "store",
        "journal",
        "guarded",
        "state",
    ],
)
def test_unsupported_graph_rejected(case: str) -> None:
    graph = _graph("a", "b", max_steps=2 if case == "limit" else 10)
    if case == "cycle":
        graph.add_edge("join", "split").unwrap()
    elif case == "conditional":
        graph.add_conditional_edges("join", lambda state: "x", {"x": None}).unwrap()
    elif case == "retry":
        graph.set_retry_policy("a", RetryPolicy()).unwrap()
    elif case == "store":
        graph.checkpoint_store = HistoryCheckpointStore(graph.checkpoint_store)
    elif case == "guarded":
        graph.boundary = lambda stage, target, context: None
    elif case == "journal":
        graph.execution_journal = InMemoryExecutionJournal()
    elif case == "state":
        graph.max_state_bytes = 8
    elif case == "missing":
        graph.add_edge("join", "absent").unwrap()
    elif case == "nested":
        graph.add_node("c", pure_node).unwrap()
        graph.add_fan_out("a", ["c"], "join").unwrap()
    elif case in ("child", "handler"):
        if case == "child":
            graph.add_subworkflow("last", Workflow("child")).unwrap()
        else:
            graph.add_node("last", lambda ctx: {}).unwrap()
        graph.add_edge("join", "last").unwrap()
    with pytest.raises(DurableError, match="UNSUPPORTED_GRAPH"):
        compile_graph(graph, "v1")


@pytest.mark.durable
@pytest.mark.parametrize("lost", ["long_branch", "a"])
def test_graph_recovery_and_ordered_join(durable_db: Database, lost: str) -> None:
    ws = "graph-" + uuid4().hex
    client = DurableClient(durable_db, ws)
    first = replace(durable_db, user="maple_test_worker")
    second = replace(durable_db, user="maple_test_client")
    for db in (first, second):
        durable_db.grant(db.user, ws, "worker", "report@v1")
    durable_db.grant(durable_db.user, ws, "submitter")
    branches = ("long_branch", "a")
    plan = compile_graph(_graph(*branches), "v1")
    plan.define(durable_db, ws)
    with pytest.raises(DurableError, match="VERSION_CONFLICT"):
        compile_graph(_graph(*reversed(branches)), "v1").define(durable_db, ws)
    receipt = plan.submit(client, "request", 2)
    rid = receipt["run_id"]
    with pytest.raises(DurableError, match="INVALID_HANDLERS"):
        plan.worker(first, ws, "wrong", {"unknown": lambda p, prev, k: None})

    with plan.worker(
        first,
        ws,
        "initial",
        {
            "read": lambda p, prev, k: p + 1,
            "split": lambda p, prev, k: prev["read"] * 2,
        },
    ) as initial:
        assert initial.run_once() and initial.run_once()
    # The lost worker disappears after claiming a single branch.
    token = Registry(first, ws).register("lost", ["report@v1"])
    claim = first.call("claim_task", ws, "lost", token, "report@v1", 30, f'["{lost}"]')
    assert claim["name"] == lost
    handlers = {
        "long_branch": lambda p, prev, k: prev["split"] + 1,
        "a": lambda p, prev, k: prev["split"] + 2,
        "join": lambda p, prev, k: list(prev.values()),
    }
    with plan.worker(first, ws, "sibling", handlers) as sibling:
        assert sibling.run_once()
        assert not sibling.run_once()
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.tasks SET lease_until=now() WHERE task_id=%s",
            (claim["task_id"],),
        )
        assert cur.rowcount == 1
    resumed = compile_graph(_graph(*branches), "v1")
    assert resumed.submit(client, "request", 2) == receipt
    with resumed.worker(second, ws, "replacement", handlers) as worker:
        assert worker.run_once() and worker.run_once()
        assert not worker.run_once()
    assert client.result(rid) == {"join": [7, 8]}
    before = client.history(rid)
    with pytest.raises(DurableError, match="STALE_LEASE"):
        first.call(
            "finish_task",
            ws,
            "lost",
            token,
            claim["task_id"],
            claim["generation"],
            "success",
            "0",
        )
    completed = [e for e in before if e["kind"] == "completed"]
    assert [e["action"] for e in completed] == [
        "read",
        "split",
        next(b for b in branches if b != lost),
        lost,
        "join",
    ]
    assert completed[-2]["generation"] == 2
    assert {e["principal"] for e in completed} == {first.user, second.user}
    assert resumed.submit(client, "request", 2) == receipt
    with pytest.raises(DurableError, match="IDEMPOTENCY_CONFLICT"):
        resumed.submit(client, "request", 3)
    assert client.history(rid) == before


@pytest.mark.durable
def test_stale_worker_topology_refused_before_claim(durable_db: Database) -> None:
    ws = "graph-" + uuid4().hex
    worker = replace(durable_db, user="maple_test_worker")
    expected = compile_graph(_graph("left", "right"), "v1")
    stale = compile_graph(_graph("right", "left"), "v1")
    expected.define(durable_db, ws)
    handlers = {"join": lambda payload, prior, key: list(prior.values())}
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        expected.worker(worker, ws, "unauthorized", handlers)
    durable_db.grant(worker.user, ws, "worker", "report@v1")
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        stale.worker(worker, ws, "stale", handlers)
    assert Registry(worker, ws).discover("report@v1") == []
