# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline graph replay through the real policy and checkpoint boundaries."""

import json
from typing import Any

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import StagePolicy
from maple.harness.guardrails import simulate


def graph(**changes: Any) -> GraphDefinition:
    spec = dict(
        version=1,
        name="demo",
        inputs=[],
        state={},
        entry="start",
        nodes={"start": {"next": "__end__"}},
    )
    return GraphDefinition(json.dumps({**spec, **changes}))


def policy(
    stage: str = "node.enter", target: str = "other", effect: str = "deny", **extra: Any
) -> StagePolicy:
    rule = dict(id="rule", stage=stage, target=target, effect=effect, **extra)
    return StagePolicy(
        json.dumps(
            dict(schema=1, tenant="test", revision="v1", stages=[stage], rules=[rule])
        )
    )


@pytest.mark.parametrize("fault", ["revoked", "outage"])
def test_reader_failures_prevent_start(fault: str) -> None:
    report = simulate(graph(), policy(), {}, {}, fault=fault)
    assert report.status == "failed"
    assert report.blocked == ("checkpoint.save",)
    assert not report.attempted


def test_denied_transition_is_only_attempted() -> None:
    for guard in (
        policy("edge.traverse", "start:__end__"),
        policy(
            "checkpoint.save",
            "start",
            when={"key": "step_count", "op": "gt", "value": 0},
        ),
    ):
        report = simulate(graph(), guard, {}, {})
        assert report.status == "failed"
        assert report.attempted == report.missing == ("start:__end__",)
        assert not report.covered
        assert report.blocked == guard.stages


def test_selector_covers_destination_once() -> None:
    route = graph(
        state={"answer": "string"},
        nodes={
            "start": {
                "writes": ["answer"],
                "select": "answer",
                "routes": {"yes": "done", "ok": "done", "no": "__end__"},
            },
            "done": {"next": "__end__"},
        },
    )
    report = simulate(route, policy(), {}, {"start": {"answer": "yes"}})
    assert report.status == "completed"
    assert report.covered == report.attempted == ("done:__end__", "start:done")
    assert report.missing == ("start:__end__",)
    rejected = simulate(route, policy(), {}, {"start": {"answer": "private-canary"}})
    assert rejected.status == "failed"
    assert "private-canary" not in repr(rejected)
    assert not rejected.attempted


def test_failed_fork_has_no_committed_edges() -> None:
    fork = graph(
        nodes={
            "start": {"fork": ["a", "b"], "join": "done"},
            "a": {},
            "b": {},
            "done": {"next": "__end__"},
        }
    )
    failure = simulate(fork, policy(), {}, {}, fault="node_error:b")
    assert failure.status == "failed"
    assert failure.attempted == ("start:a", "start:b")
    assert not failure.covered
    success = simulate(fork, policy(), {}, {})
    assert (
        success.covered
        == failure.missing
        == ("a:done", "b:done", "done:__end__", "start:a", "start:b")
    )


def test_nested_approval_replay_is_repeatable() -> None:
    nested = graph(
        nodes={
            "start": {
                "subgraph": json.loads(
                    graph(entry="child", nodes={"child": {"next": "__end__"}}).to_json()
                ),
                "next": "__end__",
            }
        }
    )
    guard = policy("node.enter", "child", "require_approval")
    paused = simulate(nested, guard, {}, {})
    assert paused.status == "interrupted" and paused.approvals == 0
    events = []
    report = simulate(
        nested, guard, {}, {}, approve=True, observe=lambda *args: events.append(args)
    )
    assert report == simulate(nested, guard, {}, {}, approve=True)
    assert report.status == "completed" and report.approvals == 1
    assert report.covered == ("child:__end__", "start:__end__")
    assert [event[1] for event in events].count("require_approval") == 2


def test_rejects_non_synthetic_data_without_calling_it() -> None:
    calls = []
    cases: tuple[dict[str, Any], ...] = (
        {"outputs": {"start": lambda: calls.append(1)}},
        {"outputs": {"other": {}}},
        {"inputs": {"x": float("nan")}},
        {"outputs": {"start": {"key": "a" * 65537}}},
        {"fault": "node_error:other"},
        {"fault": "unknown"},
        {"approve": "true"},
    )
    for kwargs in cases:
        with pytest.raises(ValueError):
            simulate(graph(), policy(), **{"inputs": {}, "outputs": {}, **kwargs})
    assert not calls


def test_bounded_loop_preserves_prior_commits() -> None:
    loop = graph(max_steps=100000, nodes={"start": {"next": "start"}})
    report = simulate(
        loop, policy(target="start", effect="require_approval"), {}, {}, approve=True
    )
    assert report.status == "interrupted"
    assert report.approvals == 128
    assert report.covered == ("start:start",)


def test_entry_limit_bounds_large_graph_budget() -> None:
    loop = graph(max_steps=100000, nodes={"start": {"next": "start"}})
    events = []
    report = simulate(loop, policy(), {}, {}, observe=lambda *args: events.append(args))
    assert len(events) == 1024
    assert report.status == "failed"
    assert report.blocked == ("node.enter",)
    assert report.covered == ("start:start",)


def test_repeated_subgraph_edges_share_one_policy_target() -> None:
    nested = graph(
        nodes={"start": {"subgraph": json.loads(graph().to_json()), "next": "__end__"}}
    )
    report = simulate(nested, policy(), {}, {})
    assert report.status == "completed"
    assert report.covered == ("start:__end__",)
    assert report.missing == ()


def test_parallel_children_cannot_race_for_the_last_entry() -> None:
    child = {"subgraph": json.loads(graph().to_json())}
    fork = graph(
        nodes={
            "start": {"fork": ["a", "b"], "join": "done"},
            "a": child,
            "b": child,
            "done": {"next": "__end__"},
        }
    )
    with pytest.raises(ValueError, match="subgraph branch"):
        simulate(fork, policy(), {}, {})
