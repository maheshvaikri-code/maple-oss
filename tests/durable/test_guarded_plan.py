# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Admission and authority protocol for guarded graphs."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import Mock

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import Guardrails, StagePolicy, WorkflowGuard
from maple.durable._guarded import GuardedPlan
from maple.durable.db import Database, DurableError


def graph(**changes: Any) -> GraphDefinition:
    spec = dict(
        version=1,
        name="job",
        entry="start",
        inputs=["count"],
        state={"count": "integer"},
        nodes={
            "start": {"fork": ["branch"], "join": "end"},
            "branch": {},
            "end": {"next": "__end__"},
        },
    )
    return GraphDefinition(json.dumps({**spec, **changes}))


def policy(
    stage: str = "node.enter",
    target: str = "end",
    tenant: str = "lab",
    revision: str = "r1",
    effect: str = "require_approval",
) -> StagePolicy:
    rule = dict(id="review", stage=stage, effect=effect)
    if target:
        rule["target"] = target
    return StagePolicy(
        json.dumps(
            dict(
                schema=1, tenant=tenant, revision=revision, stages=[stage], rules=[rule]
            )
        )
    )


@pytest.mark.parametrize("effects", [("start",), ("branch",), ("unknown",), "end"])
def test_reject_unsafe_effects(effects: Any) -> None:
    with pytest.raises(DurableError, match="INVALID_PLAN"):
        GuardedPlan(graph(), policy(), "1", effects=effects)


@pytest.mark.parametrize(
    "rules",
    [
        policy("run.retry", effect="deny"),
        policy("tool.after", effect="deny"),
        policy("edge.traverse", "start:end", effect="deny"),
        policy("branch.start", "start", effect="deny"),
        policy("node.enter", "typo", effect="deny"),
        policy("node.exit"),
        policy("tool.before"),
        policy(target="branch"),
        policy(target=""),
        policy(target="missing"),
        policy(tenant="lab:2"),
    ],
)
def test_reject_unsupported_policy(rules: StagePolicy) -> None:
    with pytest.raises(DurableError, match="INVALID_PLAN"):
        GuardedPlan(graph(), rules, "1")


@pytest.mark.parametrize(
    "source",
    [
        graph(required_stages=["join.commit"]),
        graph(nodes={"start": {"next": "__end__"}, "lost": {"next": "__end__"}}),
        graph(
            nodes={
                "start": {"subgraph": json.loads(graph().to_json()), "next": "__end__"}
            }
        ),
    ],
)
def test_reject_invalid_topology_or_missing_stage(source: GraphDefinition) -> None:
    with pytest.raises(DurableError, match="INVALID_PLAN"):
        GuardedPlan(source, policy(target="start"), "1")


def test_snapshot_binds_graph_rules_and_effects() -> None:
    source = graph(required_stages=["node.enter"])
    plan = GuardedPlan(source, policy(), "1", effects=["end"])
    assert (plan.workspace, plan.cap, plan.effects) == ("lab", "job@1", {"end"})
    assert len(bytes.fromhex(plan.fingerprint)) == 32
    assert (
        plan.fingerprint
        == GuardedPlan(source, policy(), "1", effects={"end"}).fingerprint
    )
    assert plan.fingerprint != GuardedPlan(source, policy(), "1").fingerprint
    assert (
        plan.fingerprint
        != GuardedPlan(source, policy(revision="r2"), "1", effects=["end"]).fingerprint
    )
    assert (
        plan.fingerprint
        != GuardedPlan(graph(), policy(), "1", effects=["end"]).fingerprint
    )
    saved = source.to_json()
    source._spec.clear()
    plan.graph._spec.clear()
    assert plan.graph.to_json() == saved
    with pytest.raises(DurableError, match="INVALID_PLAN"):
        GuardedPlan(graph(), policy(), "1@2")


@pytest.mark.parametrize(
    "state",
    [{}, {"count": True}, {"count": 1.0}, {"count": {}}, {"count": 1, "extra": 0}],
)
def test_invalid_state_never_submits_or_dispatches(state: dict[str, Any]) -> None:
    db = Mock(spec=Database)
    plan = GuardedPlan(graph(), policy(), "1")
    with pytest.raises(DurableError, match="INVALID_INPUT"):
        plan.submit(db, "run", state)
    db.call.assert_not_called()
    handler = Mock(return_value={})
    workflow = plan.graph.compile(
        dict.fromkeys(["start", "branch", "end"], handler),
        boundary=WorkflowGuard(Guardrails(plan.workspace, plan.policy)),
    )
    assert workflow.run(state, run_id="run").is_err()
    handler.assert_not_called()


def test_client_pins_each_operation() -> None:
    db = Mock(spec=Database)
    plan = GuardedPlan(graph(), policy(), "1")
    db.call.return_value = {"state": "ready"}
    plan.submit(db, "run", {"count": 1})
    plan.approve(db, "run", "request")
    plan.sweep(db, "run")
    plan.resolve(db, "run", "ticket-3")
    assert plan.status(db, "run") == {"state": "ready"}
    plan.revoke(db)
    commands = []
    for call in db.call.call_args_list:
        name, workspace, cap, run, op, body = call.args
        assert (name, workspace, cap) == ("guard_action", "lab", "job@1")
        assert run == "run" or op == "revoke"
        data = json.loads(body)
        assert data.pop("pin") == plan.fingerprint
        commands.append((op, data))
    assert commands == [
        ("submit", {"inputs": {"count": 1}}),
        ("approve", {"request_id": "request", "ttl": 300}),
        ("sweep", {}),
        ("resolve", {"evidence": "ticket-3"}),
        ("status", {}),
        ("revoke", {}),
    ]


@pytest.mark.parametrize("edge", ["start:branch", "branch:end", "end:__end__"])
def test_deny_targets_can_reference_actual_edges(edge: str) -> None:
    plan = GuardedPlan(graph(), policy("edge.traverse", edge, effect="deny"), "1")
    assert plan.policy.rules[0].target == edge


def test_nonfinite_number_never_submitted() -> None:
    db = Mock(spec=Database)
    plan = GuardedPlan(graph(state={"count": "number"}), policy(), "1")
    with pytest.raises(DurableError, match="INVALID_INPUT"):
        plan.submit(db, "run", {"count": float("inf")})
    db.call.assert_not_called()
