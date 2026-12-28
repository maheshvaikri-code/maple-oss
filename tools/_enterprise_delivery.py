"""Offline delivery checks. Only synthetic no-op graphs are executed."""

from __future__ import annotations

import json
import re
from hashlib import sha256
from importlib import metadata

from maple import __version__
from maple.autonomy.graph import GraphDefinition
from maple.autonomy.workflow import WorkflowContext
from maple.connect.contract import Operation
from maple.connect.local import local_operations
from maple.connect.reporting import compatibility

_LOCAL = {"catalog.lookup", "records.lookup", "inventory.lookup"}
_MAX_NODES = 32
_FILES = {"installation", "connectors", "graph"}


def installation() -> str:
    """Compare installed metadata to the imported version and expected CLI binding."""
    try:
        dist = metadata.distribution("maple-oss")
    except metadata.PackageNotFoundError:
        return "source-only"
    targets = [
        entry.value
        for entry in dist.entry_points
        if entry.group == "console_scripts" and entry.name == "maple"
    ]
    if dist.version != __version__ or targets != ["maple.cli:main"]:
        raise ValueError("MAPLE installation metadata drift")
    return "metadata-matched"


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def certify(operations: list[Operation]) -> bytes:
    """Pin the exact read-only lookup contracts. Never call a supplied handler."""
    if type(operations) is not list or len(operations) != len(_LOCAL):
        raise ValueError("unexpected connector count")
    records = {}
    for op in operations:
        if (
            type(op) is not Operation
            or type(op.name) is not str
            or len(op.name) > 64
            or op.name not in _LOCAL
            or op.name in records
            or op.fields != ("id",)
            or op.approval is not False
            or op.credential is not None
            or compatibility(op) != "compatible"
        ):
            raise ValueError("connector declaration drift")
        records[op.name] = dict(
            fields=op.fields, approval=op.approval, credential_required=False
        )
    return _canonical(records)


def migrate(source: object) -> GraphDefinition:
    """Translate v1 node IDs and directed pairs forming one stateless linear chain."""
    if (
        type(source) is not dict
        or len(source) != 3
        or source.keys() != {"version", "nodes", "edges"}
        or type(source["version"]) is not int
        or source["version"] != 1
    ):
        raise ValueError("unsupported migration format")
    nodes, edges = source["nodes"], source["edges"]
    if (
        type(nodes) is not list
        or not 1 <= len(nodes) <= _MAX_NODES
        or any(
            type(n) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", n)
            for n in nodes
        )
        or len(set(nodes)) != len(nodes)
        or type(edges) is not list
        or len(edges) != len(nodes) - 1
    ):
        raise ValueError("expected distinct nodes and linear edges")
    successors: dict[str, str] = {}
    roots = set(nodes)
    for edge in edges:
        if (
            type(edge) is not list
            or len(edge) != 2
            or any(type(n) is not str or n not in nodes for n in edge)
        ):
            raise ValueError("unsupported edge")
        start, end = edge
        if start in successors or end not in roots:
            raise ValueError("unsupported branching or join")
        successors[start] = end
        roots.remove(end)
    entry = roots.pop()
    cursor = entry
    for _ in nodes:
        if cursor == "__end__":
            raise ValueError("disconnected cycle")
        cursor = successors.get(cursor, "__end__")
    spec = dict(
        version=1,
        name="migration",
        state={},
        inputs=[],
        entry=entry,
        nodes={node: {"next": successors.get(node, "__end__")} for node in nodes},
    )
    return GraphDefinition(json.dumps(spec))


def manifest(files: dict[str, bytes]) -> bytes:
    """Canonical v1 content hashes, independent of paths and timestamps."""
    if (
        type(files) is not dict
        or len(files) != len(_FILES)
        or files.keys() != _FILES
        or any(
            type(data) is not bytes or not 1 <= len(data) <= 65536
            for data in files.values()
        )
    ):
        raise ValueError("invalid evidence bundle")
    return _canonical(
        {
            "version": 1,
            "sha256": {key: sha256(data).hexdigest() for key, data in files.items()},
        }
    )


def verify(files: dict[str, bytes], expected: bytes) -> None:
    """Compare with an independently retained manifest. No authenticity claim."""
    if type(expected) is not bytes or manifest(files) != expected:
        raise ValueError("evidence mismatch")


def _noop(context: WorkflowContext) -> dict[str, str]:
    return {}


def exercise() -> dict[str, object]:
    mode = installation()
    operations = local_operations("/")
    nodes = ["prepare", "check", "finish"]
    graph = migrate(
        dict(version=1, nodes=nodes, edges=[["prepare", "check"], ["check", "finish"]])
    )
    restored = GraphDefinition(graph.to_json())
    run = restored.compile({name: _noop for name in nodes}).run({}).unwrap()
    if run.status != "completed" or run.completed_nodes != nodes:
        raise RuntimeError("migration order mismatch")
    files = {
        "installation": _canonical(dict(version=__version__, mode=mode)),
        "connectors": certify(operations),
        "graph": graph.to_json().encode(),
    }
    expected = manifest(files)
    verify(
        dict(
            files,
            connectors=certify(operations[::-1]),
            graph=restored.to_json().encode(),
        ),
        expected,
    )
    return dict(
        installation=mode,
        connectors=len(operations),
        nodes=len(run.completed_nodes),
        manifest_sha256=sha256(expected).hexdigest(),
    )
