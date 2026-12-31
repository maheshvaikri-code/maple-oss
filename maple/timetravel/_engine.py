# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Run one isolated segment of a trusted simulation graph (ADR 266)."""

from __future__ import annotations

import json
import time
from copy import deepcopy
from dataclasses import replace
from typing import TypeVar

from maple.autonomy.workflow import (
    END,
    CheckpointStore,
    Error,
    InMemoryCheckpointStore,
    Workflow,
    WorkflowCheckpoint,
    WorkflowContext,
    _copy_json,
    _valid_identifier,
)
from maple.core.result import Result

_T = TypeVar("_T")
_MAX_BYTES = 4 * 1024 * 1024


def _checked(result: Result[_T, Error]) -> _T:
    if result.is_err():
        raise ValueError("workflow rejected timeline operation")
    return result.unwrap()


def _validate_graph(graph: Workflow, depth: int = 0) -> None:
    if depth > 16 or graph.execution_journal is not None:
        raise ValueError("expected a bounded simulation without an execution journal")
    _checked(graph.validate())
    for child in graph._subworkflows.values():
        if type(child.checkpoint_store) is not InMemoryCheckpointStore:
            raise ValueError("nested workflows require fresh in-memory stores")
        _validate_graph(child, depth + 1)


def _child_id(graph: Workflow, child: Workflow, cp: WorkflowCheckpoint) -> str:
    node = cp.next_node or END
    ctx = WorkflowContext(
        state=cp.state,
        run_id=cp.run_id,
        node_name=node,
        execution_key=graph._execution_key(cp.run_id, cp.step_count, node),
        retry_count=cp.retry_counts.get(node, 0),
    )
    return graph._subworkflow_run_id(child, ctx)


def _snapshot(graph: Workflow, cp: WorkflowCheckpoint) -> dict:
    frame = deepcopy(cp.to_dict())
    if cp.error is not None:
        # Native error details may contain handler exceptions or rejected data.
        kind = cp.error.get("errorType")
        frame["error"] = {
            "errorType": (
                kind
                if isinstance(kind, str)
                and kind.isidentifier()
                and kind.isupper()
                and len(kind) <= 64
                else "WORKFLOW_FAILURE"
            )
        }
    child = graph._subworkflows.get(cp.next_node or END)
    if cp.status == "interrupted" and child is not None:
        nested = _checked(child.checkpoint_store.load(_child_id(graph, child, cp)))
        if nested is not None and nested.status == "interrupted":
            frame["_child"] = _snapshot(child, nested)
    return frame


class _Recorder(InMemoryCheckpointStore):
    """Stop on overflow instead of silently evicting the initial frame."""

    def __init__(self, graph: Workflow) -> None:
        super().__init__()
        self.graph = graph
        self.frames: list[dict] = []
        self.remaining = _MAX_BYTES

    def save(
        self, checkpoint: WorkflowCheckpoint, expected_version: int | None = None
    ) -> Result[WorkflowCheckpoint, Error]:
        result = super().save(checkpoint, expected_version)
        frame = _snapshot(self.graph, _checked(result))
        self.remaining -= (
            len(json.dumps(frame, ensure_ascii=False, separators=(",", ":")).encode())
            + 1
        )
        if self.remaining < 1:
            raise ValueError("workflow history exceeds journal limit")
        self.frames.append(frame)
        return result


def _edit(
    graph: Workflow,
    cp: WorkflowCheckpoint,
    changes: dict,
    reducers: dict,
    as_node: str | None,
) -> None:
    branches = {b for group, _ in graph._parallel_edges.values() for b in group}
    if as_node is not None and (
        as_node not in graph._nodes
        or as_node in branches
        or as_node in graph._parallel_edges
    ):
        raise ValueError("as_node must identify a single non-parallel node")
    for key, value in _checked(
        _copy_json(changes, max_state_bytes=graph.max_state_bytes)
    ).items():
        if key in reducers and key in cp.state:
            value = reducers[key](cp.state[key], value)
        cp.state[key] = value
    cp.state = _checked(_copy_json(cp.state, max_state_bytes=graph.max_state_bytes))
    source = as_node or (cp.completed_nodes[-1] if cp.completed_nodes else None)
    if graph._check_output(cp, source or cp.next_node or END, cp.state):
        raise ValueError("workflow boundary rejected edits")
    if source and source not in branches:
        target = _checked(graph._next_node(source, deepcopy(cp.state)))
        if graph._check(
            "edge.traverse", cp, source, target=f"{source}:{target or END}"
        ):
            raise ValueError("workflow boundary rejected routing")
        cp.next_node = target


def _seed(
    graph: Workflow,
    uid: str,
    frame: dict,
    store: CheckpointStore,
    changes: dict,
    reducers: dict,
    as_node: str | None,
    resume: bool,
) -> WorkflowCheckpoint:
    parent = WorkflowCheckpoint.from_dict(frame)
    if (
        parent.run_id == uid
        or parent.workflow_name != graph.name
        or parent.version < 1
        or parent.status == "failed"
        or parent.error is not None
        or parent.retry_after is not None
        or parent.branch_retry_after
        or (parent.status == "completed") != (parent.next_node is None)
        or (parent.next_node is not None and parent.next_node not in graph._nodes)
        or any(n not in graph._nodes for n in parent.completed_nodes)
        or (parent._initial_digest is None) != (graph.boundary is None)
        or frame.keys() - {"_child", "_route_source"} != parent.to_dict().keys()
        or type(parent.step_count) is not int
        or type(parent.version) is not int
        or parent.step_count > len(parent.completed_nodes)
        or (parent.status != "interrupted" and parent.interrupt_payload is not None)
    ):
        raise ValueError("checkpoint cannot be continued safely")
    cp = replace(
        parent,
        run_id=uid,
        version=0,
        created_at=time.time(),
        state=_checked(_copy_json(parent.state, max_state_bytes=graph.max_state_bytes)),
    )
    if resume:
        if cp.status != "interrupted" or changes or as_node is not None:
            raise ValueError("resume requires an unchanged interrupted checkpoint")
        node = cp.next_node or END
        child = graph._subworkflows.get(node)
        if child is not None:
            nested = frame.get("_child")
            if not isinstance(nested, dict) or nested.get("run_id") != _child_id(
                graph, child, parent
            ):
                raise ValueError("missing interrupted child checkpoint")
            child_uid = _child_id(graph, child, cp)
            child_cp = _seed(
                child, child_uid, nested, child.checkpoint_store, {}, {}, None, True
            )
            cp.interrupt_payload = {
                "subworkflow": child.name,
                "run_id": child_uid,
                "payload": child_cp.interrupt_payload,
            }
        elif node in graph._parallel_edges and any(
            b in graph._subworkflows for b in graph._parallel_edges[node][0]
        ):
            raise ValueError("cannot restore nested parallel interrupts")
    else:
        cp.interrupt_payload = None
        if changes or as_node is not None:
            _edit(graph, cp, changes, reducers, as_node or frame.get("_route_source"))
        cp.status = "completed" if cp.next_node is None else "running"
    return _checked(graph._save(store, cp, cp.next_node or END))


def execute(
    workflow: Workflow,
    uid: str,
    *,
    initial: dict | None = None,
    checkpoint: dict | None = None,
    changes: dict | None = None,
    answer: object = None,
    resume: bool = False,
    as_node: str | None = None,
    reducers: dict | None = None,
) -> list[dict]:
    """Capture every committed transition from a fresh host-provided Workflow."""
    if (
        (initial is None) == (checkpoint is None)
        or _valid_identifier(uid, "run_id")
        or type(resume) is not bool
        or (answer is not None and not resume)
        or (changes is not None and not isinstance(changes, dict))
        or (as_node is not None and not isinstance(as_node, str))
    ):
        raise ValueError("invalid execution inputs")
    _validate_graph(workflow)
    store = _Recorder(workflow)
    if initial is not None:
        if resume or changes is not None or as_node is not None:
            raise ValueError("start requires only initial state")
        _checked(workflow.run(initial, run_id=uid, checkpoint_store=store))
    elif checkpoint is not None:
        cp = _seed(
            workflow,
            uid,
            checkpoint,
            store,
            changes or {},
            reducers or {},
            as_node,
            resume,
        )
        if resume:
            value = _checked(
                _copy_json(answer, max_state_bytes=workflow.max_state_bytes)
            )
            _checked(workflow.resume(uid, resume_value=value, checkpoint_store=store))
        elif cp.status == "running":
            _checked(workflow.recover(uid, checkpoint_store=store))
    # An explicit routing attribution need not be the last executed node.
    # Keep it across seeds, retries and interrupts until another step commits.
    if checkpoint is not None:
        source = as_node or checkpoint.get("_route_source")
        if source is not None:
            for frame in store.frames:
                if frame["step_count"] != checkpoint["step_count"]:
                    break
                frame["_route_source"] = source
    return store.frames
