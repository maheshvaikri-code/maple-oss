# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Translate stateless v1 topology data without compiling or running it."""

from __future__ import annotations

import json
import re
import sys
from typing import Any

from maple.autonomy.graph import GraphDefinition

_MAX_BYTES = 65536


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate field")
    return fields


def _number(token: str) -> int:
    # The only numeric literal in this format is the integer version.
    if token != "1":
        raise ValueError("invalid number")
    return 1


def _waves(raw: bytes) -> list[list[str]]:
    if type(raw) is not bytes or len(raw) > _MAX_BYTES:
        raise ValueError("invalid input")
    source = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_object,
        parse_int=_number,
        parse_float=_number,
        parse_constant=_number,
    )
    if (
        type(source) is not dict
        or source.keys() != {"version", "nodes", "edges"}
        or type(source["version"]) is not int
        or source["version"] != 1
    ):
        raise ValueError("unsupported format")
    nodes, edges = source["nodes"], source["edges"]
    if (
        type(nodes) is not list
        or not 1 <= len(nodes) <= 16
        or any(
            type(n) is not str or not re.fullmatch("[a-z][a-z0-9]{0,57}", n)
            for n in nodes
        )
        or len(nodes) != len(set(nodes))
        or type(edges) is not list
    ):
        raise ValueError("invalid topology")
    parents: dict[str, set[str]] = {n: set() for n in nodes}
    for edge in edges:
        if (
            type(edge) is not list
            or len(edge) != 2
            or any(type(n) is not str or n not in parents for n in edge)
        ):
            raise ValueError("invalid edge")
        start, end = edge
        if start in parents[end]:
            raise ValueError("duplicate edge")
        parents[end].add(start)

    waves: list[list[str]] = []
    previous: set[str] = set()
    done: set[str] = set()
    while parents:
        ready = {n for n, deps in parents.items() if deps <= done}
        # No bypass edges or partial joins. Each branch group needs a
        # singleton before and after it for Core's fork/join representation.
        if (
            not 1 <= len(ready) <= 8
            or (len(ready) > 1 and len(previous) != 1)
            or any(parents[n] != previous for n in ready)
        ):
            raise ValueError("unsupported dependencies")
        for n in ready:
            del parents[n]
        waves.append(sorted(ready))
        done.update(ready)
        previous = ready
    if len(previous) != 1:
        raise ValueError("missing common output")
    return waves


def convert(raw: bytes) -> dict[str, Any]:
    """Return Core and Web definitions or raise ValueError for unsupported data."""
    try:
        waves = _waves(raw)
    except (ValueError, RecursionError):
        raise ValueError("invalid workflow topology") from None

    nodes: dict[str, dict[str, Any]] = {}
    steps = []
    for i, wave in enumerate(waves):
        for name in wave:
            steps.append(
                dict(
                    id=name,
                    capability="trial-" + name,
                    after=waves[i - 1].copy() if i else [],
                )
            )
            if len(wave) > 1:
                nodes[name] = {}
            elif i + 1 == len(waves):
                nodes[name] = {"next": "__end__"}
            elif len(waves[i + 1]) == 1:
                nodes[name] = {"next": waves[i + 1][0]}
            else:
                nodes[name] = {"fork": waves[i + 1], "join": waves[i + 2][0]}
    core = dict(
        version=1, name="migration", state={}, inputs=[], entry=waves[0][0], nodes=nodes
    )
    web = dict(
        version=1,
        name="migration",
        timeoutMs=5000,
        maxTokens=16,
        maxSteps=len(steps),
        output=waves[-1][0],
        nodes=steps,
    )
    graph = GraphDefinition(json.dumps(core))
    return {"core": json.loads(graph.to_json()), "web": web}


def main() -> int:
    try:
        if len(sys.argv) != 1:
            raise ValueError("unexpected arguments")
        result = convert(sys.stdin.buffer.read(_MAX_BYTES + 1))
        data = json.dumps(result, sort_keys=True, separators=(",", ":"))
        sys.stdout.buffer.write((data + "\n").encode())
    except (ValueError, OSError):
        sys.stderr.buffer.write(b"Workflow migration failed\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
