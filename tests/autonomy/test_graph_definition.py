"""Executable examples of the v1 graph wire contract."""

from __future__ import annotations

import json
from typing import Any

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.workflow import END, InMemoryCheckpointStore, WorkflowPause


def example() -> dict[str, Any]:
    return {
        "version": 1,
        "name": "invoice",
        "state": {"amount": "integer", "route": "string", "ok": "boolean"},
        "inputs": ["amount"],
        "entry": "decide",
        "nodes": {
            "decide": {
                "writes": ["route"],
                "select": "route",
                "routes": {"pay": "pay", "stop": END},
            },
            "pay": {"writes": ["ok"], "next": END},
        },
    }


def test_roundtrip_and_route() -> None:
    definition = GraphDefinition(json.dumps(example()))
    assert json.loads(definition.to_json()) == example()
    graph = GraphDefinition(definition.to_json()).compile(
        {
            "decide": lambda ctx: {"route": "pay" if ctx.state["amount"] else "stop"},
            "pay": lambda ctx: {"ok": True},
        }
    )
    assert graph.run({"amount": 2}).unwrap().state["ok"] is True
    assert "ok" not in graph.run({"amount": 0}).unwrap().state


@pytest.mark.parametrize(
    "state", [{}, {"amount": True}, {"amount": 2.5}, {"amount": 2, "ok": True}]
)
def test_invalid_input_never_saved_or_dispatched(state: dict[str, Any]) -> None:
    calls = []
    graph = GraphDefinition(json.dumps(example())).compile(
        {
            "decide": lambda ctx: calls.append(ctx),
            "pay": lambda ctx: None,
        }
    )
    assert graph.run(state, run_id="invalid").is_err()
    assert not calls
    assert graph.checkpoint_store.load("invalid").unwrap() is None


@pytest.mark.parametrize(
    "output",
    [
        None,
        [["route", "pay"]],
        {"route": False},
        {"route": "other"},
        {"route": "pay", "amount": 0},
    ],
)
def test_invalid_output_never_committed_or_routed(output: Any) -> None:
    calls = []
    graph = GraphDefinition(json.dumps(example())).compile(
        {
            "decide": lambda ctx: output,
            "pay": lambda ctx: calls.append(ctx),
        }
    )
    run = graph.run({"amount": 2}).unwrap()
    assert run.status == "failed"
    assert run.state == {"amount": 2}
    assert not calls


@pytest.mark.parametrize(
    "change",
    [
        {"version": True},
        {"debug": False},
        {"max_steps": 0},
        {"max_steps": True},
        {"state": {"amount": "int"}},
        {"inputs": ["unknown"]},
        {"required_stages": ["node.unknown"]},
        {"entry": "pay"},
        {"nodes": {"decide": {"next": "a:b"}, "a:b": {"next": END}}},
        {"required_stages": ["model.before"]},
        {"nodes": {"decide": {"next": "missing"}}},
        {"nodes": {"decide": {"next": END, "select": "route", "routes": {"ok": END}}}},
        {"nodes": {"decide": {"select": "amount", "routes": {"ok": END}}}},
        {"nodes": {"decide": {"next": "decide"}}},
    ],
)
def test_invalid_graph(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        GraphDefinition(json.dumps({**example(), **change})).compile(
            {
                "decide": lambda ctx: None,
                "pay": lambda ctx: None,
            }
        )


def test_duplicate_fields_rejected() -> None:
    with pytest.raises(ValueError):
        GraphDefinition('{"version":1,' + json.dumps(example())[1:])


def test_required_boundary_and_handler() -> None:
    spec = example()
    spec["required_stages"] = ["node.enter"]
    definition = GraphDefinition(json.dumps(spec))
    with pytest.raises(ValueError, match="stage"):
        definition.compile({"decide": lambda ctx: None, "pay": lambda ctx: None})
    with pytest.raises(ValueError, match="handler"):
        GraphDefinition(json.dumps(example())).compile({})


def test_loop_bound() -> None:
    spec = example()
    spec["nodes"]["decide"]["routes"]["stop"] = "decide"
    spec["max_steps"] = 2
    graph = GraphDefinition(json.dumps(spec)).compile(
        {
            "decide": lambda ctx: {"route": "stop"},
            "pay": lambda ctx: None,
        }
    )
    run = graph.run({"amount": 2}).unwrap()
    assert run.status == "failed"
    assert run.completed_nodes == ["decide", "decide"]


def test_fork_join_and_collision() -> None:
    spec = example()
    spec["nodes"] = {
        "decide": {"fork": ["a", "b"], "join": "done"},
        "a": {"writes": ["ok"]},
        "b": {"writes": ["route"]},
        "done": {"next": END},
    }
    handlers = {
        "decide": lambda ctx: None,
        "a": lambda ctx: {"ok": True},
        "b": lambda ctx: {"route": "paid"},
        "done": lambda ctx: None,
    }
    graph = GraphDefinition(json.dumps(spec)).compile(handlers)
    assert graph.run({"amount": 1}).unwrap().state == {
        "amount": 1,
        "ok": True,
        "route": "paid",
    }
    for source in ("decide", "b"):
        spec["nodes"][source]["writes"] = ["ok"]
        with pytest.raises(ValueError, match="collision"):
            GraphDefinition(json.dumps(spec)).compile(handlers)
        spec["nodes"][source]["writes"] = []


def test_nested_graph_projects_only_declared_state() -> None:
    spec = example()
    spec["nodes"] = {"decide": {"subgraph": example(), "writes": ["ok"], "next": END}}
    graph = GraphDefinition(json.dumps(spec)).compile(
        {
            "decide": lambda ctx: {"route": "pay"},
            "pay": lambda ctx: {"ok": True},
        }
    )
    assert graph.run({"amount": 1}).unwrap().state == {"amount": 1, "ok": True}


def test_definition_change_blocks_resume() -> None:
    def pause(ctx: Any) -> None:
        raise WorkflowPause("wait")

    store = InMemoryCheckpointStore()
    handlers = {"decide": pause, "pay": pause}
    spec = example()
    graph = GraphDefinition(json.dumps(spec)).compile(handlers, checkpoint_store=store)
    assert graph.run({"amount": 1}, run_id="test").unwrap().status == "interrupted"
    spec["nodes"]["decide"]["routes"]["stop"] = "pay"
    changed = GraphDefinition(json.dumps(spec)).compile(
        handlers, checkpoint_store=store
    )
    assert changed.resume("test", resume_value="yes").is_err()


def test_child_inherits_boundary_before_dispatch() -> None:
    class Guard:
        stages = {"node.enter"}

        def __call__(self, stage: str, target: str, context: Any) -> None:
            if stage == "node.enter" and target == "pay":
                raise ValueError("refused")

    spec = example()
    spec["required_stages"] = ["node.enter"]
    spec["nodes"] = {"decide": {"subgraph": example(), "writes": ["ok"], "next": END}}
    calls = []
    graph = GraphDefinition(json.dumps(spec)).compile(
        {"decide": lambda ctx: {"route": "pay"}, "pay": lambda ctx: calls.append(ctx)},
        boundary=Guard(),
    )
    run = graph.run({"amount": 1}).unwrap()
    assert run.status == "failed"
    assert run.error and run.error["errorType"] == "BOUNDARY_DENIED"
    assert not calls
