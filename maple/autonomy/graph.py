# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Strict version-one JSON authoring for local Workflow execution."""

from __future__ import annotations

import hashlib
import json
import re
from operator import itemgetter
from typing import Any, Callable, Mapping, Optional

from ..core.result import Result
from .workflow import (
    END,
    CheckpointStore,
    NodeHandler,
    NodeOutput,
    Workflow,
    WorkflowContext,
)

__all__ = ["GraphDefinition"]

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}")
_TYPES = {
    "integer": (int,),
    "number": (int, float),
    "string": (str,),
    "boolean": (bool,),
}
_STAGES = {
    "node.enter",
    "node.exit",
    "state.commit",
    "edge.traverse",
    "checkpoint.save",
    "fork.start",
    "branch.start",
    "join.commit",
    "run.resume",
    "run.retry",
    "run.recover",
}
_Boundary = Callable[[str, str, WorkflowContext], object]


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate graph field")
    return result


def _name(value: object) -> str:
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise ValueError("invalid graph identifier")
    return value


def _names(values: Any) -> set[str]:
    if not isinstance(values, list):
        raise ValueError("expected a list of identifiers")
    names = {_name(item) for item in values}
    if len(names) != len(values):
        raise ValueError("duplicate identifier")
    return names


def _validate(spec: Any, depth: int = 0) -> None:
    required = {"version", "name", "state", "inputs", "entry", "nodes"}
    if (
        depth > 8
        or not isinstance(spec, dict)
        or not required <= spec.keys()
        or spec.keys() - required - {"max_steps", "required_stages"}
    ):
        raise ValueError("invalid graph fields or nesting")
    if type(spec["version"]) is not int or spec["version"] != 1:
        raise ValueError("unsupported graph version")
    _name(spec["name"])
    limit = spec.get("max_steps", 100)
    if type(limit) is not int or not 1 <= limit <= 100_000:
        raise ValueError("invalid max_steps")
    if not _names(spec.get("required_stages", [])) <= _STAGES:
        raise ValueError("unknown workflow stage")
    schema, nodes = spec["state"], spec["nodes"]
    if not isinstance(schema, dict) or len(schema) > 256:
        raise ValueError("invalid state schema")
    for key, kind in schema.items():
        _name(key)
        if _name(kind) not in _TYPES:
            raise ValueError("unknown state type")
    if not _names(spec["inputs"]) <= schema.keys():
        raise ValueError("unknown input")
    if (
        not isinstance(nodes, dict)
        or len(nodes) > 1024
        or _name(spec["entry"]) not in nodes
    ):
        raise ValueError("invalid nodes or entry")
    _validate_nodes(spec, depth)


def _validate_nodes(spec: dict[str, Any], depth: int) -> None:
    schema, nodes = spec["state"], spec["nodes"]
    branches: set[str] = set()
    writes: dict[str, set[str]] = {}
    for name, node in nodes.items():
        _name(name)
        if not isinstance(node, dict):
            raise ValueError("invalid node")
        writes[name] = _names(node.get("writes", []))
        if not writes[name] <= schema.keys():
            raise ValueError("unknown output")
        if "fork" in node:
            group = _names(node["fork"])
            if (
                not group
                or len(group) > 8
                or branches & group
                or not group <= nodes.keys()
            ):
                raise ValueError("invalid fork")
            branches.update(group)
        if "subgraph" in node:
            child = node["subgraph"]
            _validate(child, depth + 1)
            for key in writes[name] | set(child["inputs"]):
                if key not in schema or child["state"].get(key) != schema[key]:
                    raise ValueError("incompatible subgraph state")
    if spec["entry"] in branches:
        raise ValueError("branch cannot be entry")
    _validate_routes(spec, branches, writes)


def _validate_routes(
    spec: dict[str, Any], branches: set[str], writes: dict[str, set[str]]
) -> None:
    schema, nodes = spec["state"], spec["nodes"]
    edges: dict[str, set[str]] = {}
    for name, node in nodes.items():
        routing = node.keys() - {"writes", "subgraph"}
        if name in branches:
            if routing:
                raise ValueError("branch cannot have routing")
            continue
        if routing == {"next"}:
            targets = [node["next"]]
        elif routing == {"select", "routes"}:
            key = _name(node["select"])
            routes = node["routes"]
            if (
                key not in writes[name]
                or schema[key] != "string"
                or not isinstance(routes, dict)
                or not routes
            ):
                raise ValueError("selector must write a string and declare routes")
            for route in routes:
                _name(route)
            targets = list(routes.values())
        elif routing == {"fork", "join"}:
            targets = [_name(node["join"])]
            merged = writes[name].copy()
            for branch in node["fork"]:
                if merged & writes[branch]:
                    raise ValueError("fork output collision")
                merged.update(writes[branch])
        else:
            raise ValueError("expected exactly one routing rule")
        edges[name] = {_name(target) for target in targets if target != END}
        if not edges[name] <= nodes.keys() or edges[name] & branches:
            raise ValueError("invalid route target")
    if "max_steps" not in spec:
        _reject_cycles(edges)


def _reject_cycles(edges: dict[str, set[str]]) -> None:
    # Kahn's algorithm avoids recursion on long user-supplied chains.
    incoming = dict.fromkeys(edges, 0)
    for targets in edges.values():
        for target in targets:
            incoming[target] += 1
    ready = [name for name, count in incoming.items() if not count]
    while ready:
        for target in edges[ready.pop()]:
            incoming[target] -= 1
            if not incoming[target]:
                ready.append(target)
    if any(incoming.values()):
        raise ValueError("cycles require max_steps")


def _typed(values: Mapping[str, Any], schema: dict[str, str]) -> bool:
    return all(k in schema and type(v) in _TYPES[schema[k]] for k, v in values.items())


def _checked(
    handler: NodeHandler, writes: set[str], schema: dict[str, str]
) -> NodeHandler:
    def invoke(context: WorkflowContext) -> NodeOutput:
        result = handler(context)
        if isinstance(result, Result):
            if result.is_err():
                return result
            result = result.unwrap()
        if result is not None and not isinstance(result, Mapping):
            raise ValueError("expected a mapping output")
        values = {} if result is None else dict(result)
        if values.keys() != writes or not _typed(values, schema):
            raise ValueError("node output violates declared writes")
        return values

    return invoke


def _target(name: str) -> Optional[str]:
    return None if name == END else name


def _require(result: Result[None, dict[str, Any]]) -> None:
    if result.is_err():
        raise ValueError(result.unwrap_err()["message"])


class GraphDefinition:
    """Parse bounded JSON (v1), raising ValueError on invalid definitions.

    Supply name, entry, state (key to integer, number, boolean or string),
    inputs (exact initial keys) and nodes. Each node declares exact writes
    (default empty) and either next, select/routes or fork/join. A branch
    has no routing. Use "__end__" to terminate. A select key must be a
    string written on that visit. Cycles require an explicit max_steps.
    A nested subgraph projects its inputs and the parent node's writes
    by matching keys. Optional required_stages bind to host policy.
    """

    def __init__(self, text: str) -> None:
        if not isinstance(text, str) or len(text) > 1_048_576:
            raise ValueError("expected bounded graph JSON text")
        try:
            spec = json.loads(text, object_pairs_hook=_object)
        except RecursionError as exc:
            raise ValueError("graph JSON too deep") from exc
        _validate(spec)
        self._spec = spec

    def to_json(self) -> str:
        """Return deterministic JSON with no handlers or policy code."""
        return json.dumps(self._spec, sort_keys=True, separators=(",", ":"))

    def compile(
        self,
        handlers: Mapping[str, NodeHandler],
        *,
        boundary: Optional[_Boundary] = None,
        checkpoint_store: Optional[CheckpointStore] = None,
    ) -> Workflow:
        """Bind handlers. Missing guards or unreachable nodes raise ValueError."""
        spec = self._spec
        schema = spec["state"]
        inputs = set(spec["inputs"])
        stages = set(spec.get("required_stages", []))
        if boundary is not None and not callable(boundary):
            raise ValueError("boundary must be callable")
        if not isinstance(handlers, Mapping):
            raise ValueError("expected handler mapping")
        available = getattr(boundary, "stages", ()) if stages else ()
        if not isinstance(
            available, (tuple, list, set, frozenset)
        ) or not stages.issubset(available):
            raise ValueError("missing required boundary stage")

        def check(stage: str, target: str, context: WorkflowContext) -> object:
            if not _typed(context.state, schema) or not inputs <= context.state.keys():
                raise ValueError("state violates schema")
            if (
                stage == "checkpoint.save"
                and context.step_count == 0
                and inputs != context.state.keys()
            ):
                raise ValueError("unexpected initial state")
            if boundary is not None:
                return boundary(stage, target, context)
            return None

        identity = ("guarded:" if boundary is not None else "") + self.to_json()
        digest = hashlib.sha256(identity.encode()).hexdigest()
        graph = Workflow(
            spec["name"] + "-" + digest,
            max_steps=spec.get("max_steps", 100),
            boundary=check,
            checkpoint_store=checkpoint_store,
        )
        for name, node in spec["nodes"].items():
            writes = set(node.get("writes", []))
            if "subgraph" in node:
                child = GraphDefinition(
                    json.dumps(node["subgraph"], separators=(",", ":"))
                )
                workflow = child.compile(
                    handlers, boundary=boundary, checkpoint_store=graph.checkpoint_store
                )
                _require(
                    graph.add_subworkflow(
                        name,
                        workflow,
                        input_map={k: k for k in node["subgraph"]["inputs"]},
                        output_map={k: k for k in writes},
                    )
                )
            else:
                handler = handlers.get(name)
                if not callable(handler):
                    raise ValueError("missing node handler")
                _require(graph.add_node(name, _checked(handler, writes, schema)))
        _require(graph.set_entry_point(spec["entry"]))
        for name, node in spec["nodes"].items():
            if "next" in node:
                _require(graph.add_edge(name, _target(node["next"])))
            elif "select" in node:
                _require(
                    graph.add_conditional_edges(
                        name,
                        itemgetter(node["select"]),
                        {
                            label: _target(dest)
                            for label, dest in node["routes"].items()
                        },
                    )
                )
            elif "fork" in node:
                _require(graph.add_fan_out(name, node["fork"], node["join"]))
        _require(graph.validate())
        return graph
