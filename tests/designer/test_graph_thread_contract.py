"""Exercise actual graph recovery and guarded nested calls on synthetic state."""

import json
from typing import Any, Optional

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import Guardrails, StagePolicy, WorkflowGuard
from maple.autonomy.workflow import (
    Error,
    InMemoryCheckpointStore,
    Workflow,
    WorkflowCheckpoint,
    WorkflowContext,
)
from maple.core.result import Result


def test_parent_recovery_keeps_prior_work_and_child_review() -> None:
    child = dict(
        version=1,
        name="quote",
        inputs=["amount"],
        state={"amount": "integer", "charge": "integer"},
        entry="price",
        nodes={"price": {"writes": ["charge"], "next": "__end__"}},
    )
    parent = dict(
        child,
        name="expense",
        entry="prepare",
        nodes={
            "prepare": {"next": "child"},
            "child": {"subgraph": child, "writes": ["charge"], "next": "__end__"},
        },
    )
    policy = StagePolicy(
        json.dumps(
            dict(
                schema=1,
                tenant="studio",
                revision="r1",
                stages=["node.enter"],
                rules=[
                    dict(
                        id="check",
                        stage="node.enter",
                        target="price",
                        effect="require_approval",
                    )
                ],
            )
        )
    )
    calls = []

    def execute(ctx: WorkflowContext) -> dict[str, Any]:
        calls.append(ctx.node_name)
        if ctx.node_name == "price":
            return {"charge": ctx.state["amount"] + 1}
        return {}

    def compile_graph(store: InMemoryCheckpointStore, guard: WorkflowGuard) -> Workflow:
        return GraphDefinition(json.dumps(parent)).compile(
            {"prepare": execute, "price": execute},
            checkpoint_store=store,
            boundary=guard,
        )

    def binding() -> WorkflowGuard:
        return WorkflowGuard(
            Guardrails("studio", policy, current_revision=lambda: "r1")
        )

    snapshots = []

    class Recorder(InMemoryCheckpointStore):
        def save(
            self, checkpoint: WorkflowCheckpoint, expected_version: Optional[int] = None
        ) -> Result[WorkflowCheckpoint, Error]:
            result = super().save(checkpoint, expected_version)
            snapshots.append(json.dumps(result.unwrap().to_dict()))
            return result

    flow = compile_graph(Recorder(), binding())
    assert flow.run({"amount": 9}, run_id="expense").unwrap().status == "interrupted"
    checkpoint = next(
        WorkflowCheckpoint.from_dict(row)
        for row in map(json.loads, snapshots)
        if row["next_node"] == "child" and row["status"] == "running"
    )
    fresh = InMemoryCheckpointStore()
    fresh.save(checkpoint).unwrap()
    guard = binding()
    restored = compile_graph(fresh, guard)
    waiting = restored.recover("expense").unwrap()
    assert waiting.status == "interrupted"
    assert calls == ["prepare"]
    payload = waiting.interrupt_payload
    while "payload" in payload:
        payload = payload["payload"]
    assert guard.approve(payload["request_id"], reviewer="simulation")
    result = restored.resume("expense").unwrap()
    assert result.status == "completed"
    assert result.state == {"amount": 9, "charge": 10}
    assert calls == ["prepare", "price"]
