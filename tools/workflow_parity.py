# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Exercise fixed migration fixtures in Core and supply paired Web test vectors."""

from __future__ import annotations

import json
import sys
from threading import Lock
from typing import Any

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.workflow import WorkflowContext

from .workflow_migrate import convert

_Waves = list[list[str]]
_FORK = [["start"], ["left", "right"], ["end"]]
_CASES = [
    [["solo"]],
    [["prepare"], ["review"], ["finish"]],
    _FORK,
    [["start"], ["a", "b"], ["merge"], ["c", "d"], ["done"]],
    [["start"], list("abcdefgh"), ["end"]],
    [[f"n{i}"] for i in range(16)],
]


def _source(waves: _Waves) -> bytes:
    # Declare nodes and edges backwards so declaration order cannot satisfy the test.
    nodes = [name for wave in waves for name in wave]
    edges = [
        [a, b] for before, after in zip(waves, waves[1:]) for a in before for b in after
    ]
    return json.dumps(dict(version=1, nodes=nodes[::-1], edges=edges[::-1])).encode()


_REJECT = [
    b'{"version":1,"nodes":["a"],"edges":[],"handler":"x"}',
    b'{"version":1,"nodes":["a","b"],"edges":[["a","b"],["b","a"]]}',
    b'{"version":1,"nodes":["a","b","c"],"edges":[["a","b"],["b","c"],["a","c"]]}',
    _source([["a", "b"], ["c"]]),
    _source([["a"], ["b", "c"]]),
    _source([["a"], ["b", "c"], ["d", "e"], ["f"]]),
    _source([["start"], list("abcdefghi"), ["end"]]),
    _source([[f"n{i}"] for i in range(17)]),
]


def _execute(graph: GraphDefinition, waves: _Waves, fail: str | None = None) -> None:
    order = [name for wave in waves for name in wave]
    seen: set[str] = set()
    lock = Lock()
    # Core commits a fork and its branches together. A serial chain may
    # otherwise have identical completed_nodes while losing a dependency.
    expected = {}
    commits = 0
    for i, wave in enumerate(waves):
        commits += int(len(wave) == 1)
        for node in wave:
            expected[node] = (commits - 1, set(waves[i - 1]) if i else set())

    def probe(ctx: WorkflowContext) -> dict[str, str]:
        with lock:
            name = ctx.node_name
            step, prior = expected[name]
            if name in seen or not prior <= seen or ctx.step_count != step:
                raise RuntimeError("unexpected step")
            seen.add(name)
            if name == fail:
                raise RuntimeError("synthetic branch failure")
        return {}

    run = graph.compile(dict.fromkeys(order, probe)).run({}).unwrap()
    if fail is not None:
        if (
            run.status != "failed"
            or fail not in seen
            or not run.error
            or run.error["details"]["node"] != fail
            or waves[-1][0] in seen
        ):
            raise RuntimeError("unexpected failure path")
    elif (
        run.status != "completed"
        or run.next_node is not None
        or run.completed_nodes != order
        or seen != set(order)
        or run.step_count != commits
    ):
        raise RuntimeError("execution drift")


def _exercise() -> list[dict[str, Any]]:
    for case in _REJECT:
        try:
            convert(case)
        except ValueError:
            continue
        raise RuntimeError("unsupported topology accepted")
    vectors = []
    for waves in _CASES:
        pair = convert(_source(waves))
        canonical = json.dumps(pair["core"], sort_keys=True, separators=(",", ":"))
        graph = GraphDefinition(canonical)
        if graph.to_json() != canonical:
            raise RuntimeError("unstable definition")
        _execute(graph, waves)
        if waves == _FORK:
            _execute(graph, waves, fail="right")
        vectors.append({"waves": waves, "web": pair["web"]})
    return vectors


def main() -> int:
    try:
        if sys.argv[1:] not in ([], ["--vectors"]):
            raise ValueError("unexpected arguments")
        vectors = _exercise()
        report = dict(
            passed=True,
            cases=len(vectors),
            rejected=len(_REJECT),
            failed_branch_blocked=True,
        )
        output = json.dumps(
            vectors if sys.argv[1:] else report, sort_keys=True, separators=(",", ":")
        )
        sys.stdout.buffer.write((output + "\n").encode())
    except Exception:
        sys.stderr.buffer.write(b"Workflow parity failed\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
