# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Exercise one real compiled step with a recording authority."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import patch

import pytest

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import StagePolicy
from maple.autonomy.workflow import NodeHandler, WorkflowContext, WorkflowPause
from maple.core.result import Result
from maple.durable._guarded import GuardedPlan
from maple.durable.db import Database, DurableError


class Host:
    graph = GraphDefinition(
        json.dumps(
            dict(
                version=1,
                name="demo",
                entry="one",
                inputs=["visit_count"],
                state={"visit_count": "integer"},
                nodes={"one": {"next": "two"}, "two": {"next": "__end__"}},
            )
        )
    )

    def __init__(self, effect: str = "deny", limit: int = 2) -> None:
        self.policy = StagePolicy(
            json.dumps(
                dict(
                    schema=1,
                    tenant="lab",
                    revision="r1",
                    stages=["node.enter"],
                    rules=[
                        dict(
                            id="rule",
                            stage="node.enter",
                            target="one",
                            effect=effect,
                            when=dict(key="visit_count", op="gte", value=limit),
                        )
                    ],
                )
            )
        )
        self.calls: list[str] = []
        self.checkpoint: dict[str, Any] = {}
        self.outage: str | None = None
        self.approved: str | None = None
        self.binding: str | None = None

    def _call(
        self, name: str, ws: str, cap: str, run_id: str, op: str, body: str
    ) -> Any:
        assert (name, ws, cap, run_id) == ("guard_action", "lab", "demo@1", "run")
        fields = json.loads(body)
        self.calls.append(op)
        assert fields["agent"] == "worker" and fields["token"] == "incarnation"
        if op == "claim":
            return dict(
                state="leased",
                generation=7,
                inputs={"visit_count": 0},
                checkpoint=self.checkpoint or None,
            )
        assert fields["generation"] == 7
        if self.outage == op:
            raise DurableError("STALE_LEASE")
        if op == "publish":
            self.checkpoint = fields["checkpoint"]
            self.binding = fields.get("binding")
            return fields["state"]
        if op == "dispatch":
            if fields.get("binding") != self.approved:
                return False
            self.approved = None
            return True
        assert op == "check"
        return True

    def step(self, handler: NodeHandler) -> str:
        plan = GuardedPlan(self.graph, self.policy, "1")
        with patch.object(Database, "call", side_effect=self._call):
            return plan.step(
                Database("worker", "test"),
                "run",
                "worker",
                "incarnation",
                {name: handler for name in json.loads(self.graph.to_json())["nodes"]},
                ttl=30,
            )


@pytest.mark.parametrize("operation", ["check", "dispatch"])
def test_authority_outage_prevents_handler_and_publication(operation: str) -> None:
    host = Host()
    host.outage = operation
    calls: list[WorkflowContext] = []
    with pytest.raises(DurableError, match="STALE_LEASE"):
        host.step(calls.append)
    assert not calls and "publish" not in host.calls


@pytest.mark.parametrize("failure", [WorkflowPause("private"), ValueError("private")])
def test_handler_cannot_publish_pause_or_exception(failure: Exception) -> None:
    def handler(context: WorkflowContext) -> None:
        raise failure

    host = Host()
    assert host.step(handler) == "failed"
    assert "private" not in json.dumps(host.checkpoint)
    assert host.binding is None


def test_visit_counter_overrides_untrusted_input() -> None:
    host = Host(limit=1)
    calls: list[WorkflowContext] = []
    assert host.step(calls.append) == "failed"
    assert not calls and "dispatch" not in host.calls


def test_review_binds_state_and_advances_one_step() -> None:
    host = Host("require_approval", 1)
    calls: list[WorkflowContext] = []
    assert host.step(calls.append) == "awaiting_approval"
    assert not calls and len(host.binding or "") == 64
    host.approved = host.binding
    host.checkpoint["state"]["visit_count"] = 5
    assert host.step(calls.append) == "awaiting_approval"
    assert not calls and host.binding != host.approved
    host.approved = host.binding
    assert host.step(calls.append) == "ready"
    assert [c.node_name for c in calls] == ["one"]
    assert host.step(calls.append) == "completed"
    assert [c.node_name for c in calls] == ["one", "two"]


def test_handler_result_error_is_redacted() -> None:
    host = Host()
    assert host.step(lambda _: Result.err({"details": "private"})) == "failed"
    assert "private" not in json.dumps(host.checkpoint)


def test_fork_source_approval_does_not_follow_branches() -> None:
    host = Host("require_approval", 1)
    spec = json.loads(host.graph.to_json())
    spec["nodes"].update(
        one={"fork": ["left", "right"], "join": "two"}, left={}, right={}
    )
    host.graph = GraphDefinition(json.dumps(spec))
    calls: list[WorkflowContext] = []
    assert host.step(calls.append) == "awaiting_approval"
    assert not calls
    host.approved = host.binding
    assert host.step(calls.append) == "ready"
    assert sorted(c.node_name for c in calls) == ["left", "one", "right"]
