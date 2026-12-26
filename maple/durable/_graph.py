# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private static Workflow topology adapter for the durable stage protocol."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from ..autonomy.workflow import InMemoryCheckpointStore, Workflow, WorkflowContext
from .client import DurableClient, definition
from .db import Database, DurableError
from .worker import DurableWorker, _Handler

_DEFAULT_WORKFLOW_STATE_BYTES = (
    1_048_576  # No cumulative state in the durable protocol.
)


def pure_node(context: WorkflowContext) -> None:
    """Declare a topology node. Only a worker's local implementation may run."""
    raise DurableError("DURABLE_WORKER_REQUIRED")


def _ordered(handler: _Handler, previous: tuple[str, ...]) -> _Handler:
    # PostgreSQL jsonb object order is unrelated to branch declaration order.
    def invoke(payload: Any, prior: dict[str, Any], key: str) -> object:
        if prior.keys() != set(previous):
            raise DurableError("PLAN_MISMATCH")
        return handler(payload, {name: prior[name] for name in previous}, key)

    return invoke


@dataclass(frozen=True)
class _Plan:
    name: str
    version: str
    stages: tuple[tuple[str, ...], ...]

    def steps(self) -> list[list[dict[str, Any]]]:
        return [
            [{"name": name, "policy": "pure"} for name in stage]
            for stage in self.stages
        ]

    def define(self, db: Database, workspace: str) -> None:
        db.define(workspace, self.name, self.version, self.steps())

    def submit(self, client: DurableClient, key: str, payload: object) -> Any:
        return client.submit(key, self.name, self.version, payload, self.steps())

    def worker(
        self,
        db: Database,
        workspace: str,
        agent_id: str,
        handlers: Mapping[str, _Handler],
    ) -> DurableWorker:
        """Bind a local subset. Pure handlers must tolerate repeated execution."""
        previous: tuple[str, ...] = ()
        bound = {}
        for stage in self.stages:
            for name in stage:
                if name in handlers and callable(handlers[name]):
                    bound[name] = _ordered(handlers[name], previous)
            previous = stage
        if len(bound) != len(handlers):
            raise DurableError("INVALID_HANDLERS")
        spec = definition(self.name, self.version, self.steps())
        if (
            db.call("matches_definition", workspace, self.name, self.version, spec)
            is not True
        ):
            raise DurableError("PLAN_MISMATCH")
        return DurableWorker(db, workspace, agent_id, self.name, self.version, bound)


def compile_graph(graph: Workflow, version: str) -> _Plan:
    """Snapshot a static topology before admission. Do not mutate during compilation."""
    if (
        graph.validate().is_err()
        or graph.boundary is not None
        or graph._conditional_edges
        or graph._retry_policies
        or graph.max_state_bytes != _DEFAULT_WORKFLOW_STATE_BYTES
        or graph.execution_journal is not None
        or type(graph.checkpoint_store) is not InMemoryCheckpointStore
        or any(handler is not pure_node for handler in graph._nodes.values())
    ):
        raise DurableError("UNSUPPORTED_GRAPH")

    stages: list[tuple[str, ...]] = []
    seen: set[str] = set()
    node = graph._entry_point
    # Workflow counts the source and its branch group as a single step.
    steps = 0
    while node is not None:
        steps += 1
        if steps > graph.max_steps or node in seen or node not in graph._nodes:
            raise DurableError("UNSUPPORTED_GRAPH")
        seen.add(node)
        stages.append((node,))
        if node in graph._parallel_edges:
            branches, node = graph._parallel_edges[node]
            if (
                len(branches) > graph.max_parallel_branches
                or seen.intersection(branches)
                or graph._parallel_edges.keys() & set(branches)
            ):
                raise DurableError("UNSUPPORTED_GRAPH")
            stages.append(branches)
            seen.update(branches)
        else:
            node = graph._direct_edges.get(node)

    plan = _Plan(graph.name, version, tuple(stages))
    definition(plan.name, plan.version, plan.steps())
    return plan
