# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline, synthetic coverage of guarded graph transitions."""

from __future__ import annotations

import json
from dataclasses import dataclass
from threading import Lock
from typing import Any, Callable, Optional

from ..autonomy.graph import GraphDefinition
from ..autonomy.guardrails import Guardrails, StagePolicy, WorkflowGuard
from ..autonomy.workflow import (
    Error,
    InMemoryCheckpointStore,
    WorkflowCheckpoint,
    WorkflowContext,
    WorkflowPause,
)
from ..core.result import Result

__all__ = ["Simulation", "simulate"]

_MAX_ENTRIES = 1024
_MAX_APPROVALS = 128
_MAX_BYTES = 65536
_MAX_TRACE_ROWS = 256
_MAX_TRACE_BYTES = 64 * 1024


@dataclass(frozen=True)
class Simulation:
    """Only graph edge names, fixed stages and lifecycle metadata leave replay."""

    status: str
    attempted: tuple[str, ...]
    covered: tuple[str, ...]
    missing: tuple[str, ...]
    blocked: tuple[str, ...]
    approvals: int


def _inventory(spec: dict[str, Any], leaves: set[str], edges: set[str]) -> None:
    for name, node in spec["nodes"].items():
        if "subgraph" in node:
            _inventory(node["subgraph"], leaves, edges)
        else:
            leaves.add(name)
        if "next" in node:
            edges.add(f"{name}:{node['next']}")
        elif "routes" in node:
            edges.update(f"{name}:{dest}" for dest in node["routes"].values())
        elif "fork" in node:
            # Sibling child runs could race for the final entry budget.
            if sum("subgraph" in spec["nodes"][b] for b in node["fork"]) > 1:
                raise ValueError("replay allows one subgraph branch per fork")
            for branch in node["fork"]:
                edges.update((f"{name}:{branch}", f"{branch}:{node['join']}"))


def _fixtures(
    inputs: dict[str, Any], outputs: dict[str, dict[str, Any]], leaves: set[str]
) -> None:
    if (
        type(outputs) is not dict
        or len(outputs) > len(leaves)
        or any(
            type(key) is not str or len(key) > 63 or key not in leaves
            for key in outputs
        )
    ):
        raise ValueError("expected synthetic outputs by leaf name")
    remaining = _MAX_BYTES
    for row in (inputs, *outputs.values()):
        if type(row) is not dict or len(row) > 256:
            raise ValueError("expected flat fixture objects")
        for key, value in row.items():
            if (
                type(key) is not str
                or len(key) > 63
                or type(value) not in (str, int, float, bool)
                or (type(value) is str and len(value) > remaining)
                or (type(value) is int and value.bit_length() > 1024)
            ):
                raise ValueError("invalid synthetic value")
        for chunk in json.JSONEncoder(allow_nan=False).iterencode(row):
            remaining -= len(chunk)
            if remaining < 0:
                raise ValueError("fixture data exceeds replay limit")


class _CheckpointTrace:
    """Bounded metadata from the pinned flat designer graph, never run state."""

    def __init__(self, graph: GraphDefinition) -> None:
        spec = json.loads(graph.to_json())
        fields = set(spec["state"])
        self.writes = {
            name: fields.intersection(node.get("writes", ()))
            for name, node in spec["nodes"].items()
        }
        self.edges: set[str] = set()
        _inventory(spec, set(), self.edges)
        self.rows: list[dict[str, Any]] = []
        self.truncated = False
        self.remaining = _MAX_TRACE_BYTES - 2

    def committed(self, checkpoint: WorkflowCheckpoint, edges: set[str]) -> None:
        # Called under the replay metrics lock only after a successful save.
        if self.truncated:
            return
        if len(self.rows) >= _MAX_TRACE_ROWS:
            self.truncated = True
            return
        committed = sorted(self.edges.intersection(edges))
        # GraphDefinition enforces exact writes per leaf, including fork branches.
        writes = {
            key for edge in committed for key in self.writes[edge.split(":", 1)[0]]
        }
        target = checkpoint.next_node
        row = dict(
            step=checkpoint.step_count,
            status=checkpoint.status,
            next=target if target in self.writes else None,
            edges=committed,
            writes=sorted(writes),
        )
        size = len(json.dumps(row).encode()) + 2
        if size > self.remaining:
            self.truncated = True
            return
        self.remaining -= size
        self.rows.append(row)


class _Replay(InMemoryCheckpointStore):
    """Promote a run's pending edges only on a successful advancing save."""

    def __init__(self, guard: WorkflowGuard) -> None:
        super().__init__()
        self.trace: _CheckpointTrace | None = None
        self.guard = guard
        self.stages = guard.stages
        self.entries = 0
        self.blocked: list[str] = []
        self.pending: dict[tuple[str, int], set[str]] = {}
        self.attempted: set[str] = set()
        self.covered: set[str] = set()
        self.metrics_lock = Lock()

    def __call__(self, stage: str, target: str, context: WorkflowContext) -> None:
        with self.metrics_lock:
            if stage == "edge.traverse":
                self.attempted.add(target)
                key = (context.run_id, context.step_count + 1)
                self.pending.setdefault(key, set()).add(target)
            if stage == "node.enter":
                self.entries += 1
                if self.entries > _MAX_ENTRIES:
                    self.blocked.append(stage)
                    raise PermissionError("replay budget exhausted")
        try:
            self.guard(stage, target, context)
        except (PermissionError, WorkflowPause):
            with self.metrics_lock:
                self.blocked.append(stage)
            raise

    def save(
        self, checkpoint: WorkflowCheckpoint, expected_version: Optional[int] = None
    ) -> Result[WorkflowCheckpoint, Error]:
        saved = super().save(checkpoint, expected_version)
        if saved.is_ok():
            with self.metrics_lock:
                key = (checkpoint.run_id, checkpoint.step_count)
                committed = self.pending.pop(key, set())
                self.covered.update(committed)
                if self.trace is not None:
                    self.trace.committed(saved.unwrap(), committed)
        return saved


def simulate(
    graph: GraphDefinition,
    policy: StagePolicy,
    inputs: dict[str, Any],
    outputs: dict[str, dict[str, Any]],
    *,
    fault: Optional[str] = None,
    approve: bool = False,
    observe: Optional[Callable[[str, str, str], object]] = None,
) -> Simulation:
    """Run synthetic leaf fixtures with a pinned policy and isolated checkpoints.

    Supply flat JSON rows (64 KiB combined); absent leaves return {}. Faults
    are 'outage', 'revoked' or 'node_error:<leaf>'. Approval grants at most
    128 pauses. Blocked stages include pauses even if subsequently approved.
    Stop after 1024 node entries including resumes. The trusted observer
    must be thread-safe and bounded. A fork may have one subgraph branch.

    Edges are unique policy targets (source:destination). Duplicate route
    labels leading to one destination and repeated names across subgraphs
    share coverage. Failed forks commit no fork or join edges. Child commits
    count independently of later parent failures.
    """
    return _simulate(
        graph, policy, inputs, outputs, fault=fault, approve=approve, observe=observe
    )


def _simulate(
    graph: GraphDefinition,
    policy: StagePolicy,
    inputs: dict[str, Any],
    outputs: dict[str, dict[str, Any]],
    *,
    fault: Optional[str],
    approve: bool,
    observe: Optional[Callable[[str, str, str], object]],
    trace: _CheckpointTrace | None = None,
) -> Simulation:
    if (
        type(graph) is not GraphDefinition
        or type(policy) is not StagePolicy
        or type(approve) is not bool
    ):
        raise ValueError("invalid simulation configuration")
    edges: set[str] = set()
    leaves: set[str] = set()
    graph = GraphDefinition(GraphDefinition.to_json(graph))
    _inventory(json.loads(graph.to_json()), leaves, edges)
    _fixtures(inputs, outputs, leaves)
    if fault is not None and (
        type(fault) is not str
        or len(fault) > 74
        or fault not in ("revoked", "outage")
        and fault not in {f"node_error:{name}" for name in leaves}
    ):
        raise ValueError("unknown simulation fault")

    def revision() -> str:
        if fault == "outage":
            raise RuntimeError("simulated outage")
        return "" if fault == "revoked" else policy.revision

    fixtures = {name: dict(row) for name, row in outputs.items()}

    def synthetic(context: WorkflowContext) -> dict[str, Any]:
        if fault == f"node_error:{context.node_name}":
            raise RuntimeError("simulated node failure")
        return fixtures.get(context.node_name, {})

    binding = Guardrails(
        policy.tenant, policy, current_revision=revision, observe=observe
    )
    replay = _Replay(WorkflowGuard(binding))
    replay.trace = trace
    workflow = graph.compile(
        dict.fromkeys(leaves, synthetic), boundary=replay, checkpoint_store=replay
    )
    result = workflow.run(inputs, run_id="simulation")
    approvals = 0
    while (
        approve
        and approvals < _MAX_APPROVALS
        and result.is_ok()
        and result.unwrap().status == "interrupted"
    ):
        payload = result.unwrap().interrupt_payload
        while isinstance(payload, dict) and "payload" in payload:
            payload = payload["payload"]
        if not isinstance(payload, dict) or not replay.guard.approve(
            payload.get("request_id", ""), reviewer="simulation"
        ):
            break
        approvals += 1
        result = workflow.resume("simulation")
    return Simulation(
        result.unwrap().status if result.is_ok() else "failed",
        tuple(sorted(replay.attempted)),
        tuple(sorted(replay.covered)),
        tuple(sorted(edges - replay.covered)),
        tuple(sorted(replay.blocked)),
        approvals,
    )
