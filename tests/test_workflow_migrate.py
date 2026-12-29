# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Topology migration must preserve all dependencies and reject lossy mappings."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from itertools import combinations, permutations
from pathlib import Path

import pytest

from tools.workflow_migrate import convert


def _source(nodes: object, edges: object) -> bytes:
    return json.dumps(dict(version=1, nodes=nodes, edges=edges)).encode()


_SINGLE = _source(["a"], [])


def test_exact_singleton_and_size_limit() -> None:
    assert convert(_SINGLE.ljust(65536)) == {
        "core": dict(
            version=1,
            name="migration",
            entry="a",
            state={},
            inputs=[],
            nodes={"a": {"next": "__end__"}},
        ),
        "web": dict(
            version=1,
            name="migration",
            output="a",
            maxSteps=1,
            maxTokens=16,
            timeoutMs=5000,
            nodes=[dict(id="a", capability="trial-a", after=[])],
        ),
    }
    with pytest.raises(ValueError):
        convert(_SINGLE.ljust(65537))


def test_every_four_node_graph() -> None:
    # Exhaust all simple directed graphs. A four-node portable graph must
    # be one of 24 labeled chains or 12 diamonds.
    names = list("abcd")
    possible = list(permutations(names, 2))
    allowed = set()
    for a, b, c, d in permutations(names):
        allowed.add(frozenset([(a, b), (b, c), (c, d)]))
        allowed.add(frozenset([(a, b), (a, c), (b, d), (c, d)]))
    assert len(allowed) == 36
    for size in range(len(possible) + 1):
        for edges in combinations(possible, size):
            raw = _source(names, edges)
            if frozenset(edges) not in allowed:
                with pytest.raises(ValueError):
                    convert(raw)
                continue
            result = convert(raw)
            assert result == convert(_source(names[::-1], edges[::-1]))
            web = result["web"]
            assert {
                (parent, n["id"]) for n in web["nodes"] for parent in n["after"]
            } == set(edges)
            core = result["core"]
            restored = set()
            for node, route in core["nodes"].items():
                if "fork" in route:
                    assert route["fork"] == sorted(route["fork"])
                    for branch in route["fork"]:
                        assert core["nodes"][branch] == {}
                        restored.update([(node, branch), (branch, route["join"])])
                elif "next" in route and route["next"] != "__end__":
                    restored.add((node, route["next"]))
            assert restored == set(edges)


def test_fork_join_fork_with_limits() -> None:
    root = "a" * 58
    wide = list("bcdefghi")
    narrow = list("jklmn")
    nodes = [root, *wide, "join", *narrow, "last"]
    edges = (
        [(root, n) for n in wide]
        + [(n, "join") for n in wide]
        + [("join", n) for n in narrow]
        + [(n, "last") for n in narrow]
    )
    plans = convert(_source(nodes[::-1], edges[::-1]))
    core, web = plans["core"], plans["web"]
    assert core["nodes"][root] == {"fork": wide, "join": "join"}
    assert core["nodes"]["join"] == {"fork": narrow, "join": "last"}
    assert [n["id"] for n in web["nodes"]] == nodes
    assert web["maxSteps"] == 16
    assert web["nodes"][9]["after"] == wide
    assert web["nodes"][0]["capability"] == "trial-" + root
    assert web["output"] == "last"


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{}",
        b"[]",
        b"null",
        b"\xff",
        _SINGLE.decode().encode("utf-16"),
        _SINGLE + b" {}",
        b"[" * 2000 + b"]" * 2000,
        b'{"version":1,"nodes":["a"],"edges":[],"edges":[]}',
        b'{"version":1,"nodes":["a"],"edges":[],"state":{}}',
        *(
            _SINGLE.replace(b"1", token)
            for token in [
                b"true",
                b"2",
                b"1.0",
                b"1e0",
                b"NaN",
                b"Infinity",
                b"-Infinity",
                b"9" * 32000,
            ]
        ),
        *(
            _source([n], [])
            for n in [
                "a" * 59,
                "",
                "A",
                "1",
                "a_b",
                "a-b",
                "a\n",
                "\u00e9",
                None,
                ["a"],
                {"name": "a"},
                True,
            ]
        ),
        _source(["a", "a"], []),
        _source([], []),
        _source("a", []),
        _source(["a"], {}),
        _source(["a"], [["a", "a"]]),
        *(
            _source(["a", "b"], [edge])
            for edge in ["ab", [], ["a"], ["a", "c"], ["a", "b", "c"], ["a", []]]
        ),
        _source(["a", "b"], [["a", "b"], ["a", "b"]]),
        _source(
            list("abcdefghijklmnopq"), list(zip("abcdefghijklmnop", "bcdefghijklmnopq"))
        ),
        _source(
            list("abcdefghijk"),
            [("a", n) for n in "bcdefghij"] + [(n, "k") for n in "bcdefghij"],
        ),
        _source(
            list("abcdef"),
            [
                ("a", "b"),
                ("a", "c"),
                ("b", "d"),
                ("b", "e"),
                ("c", "d"),
                ("c", "e"),
                ("d", "f"),
                ("e", "f"),
            ],
        ),
    ],
    ids=lambda raw: str(len(raw)),
)
def test_reject_unsupported_or_ambiguous_data(raw: bytes) -> None:
    with pytest.raises(ValueError, match="^invalid workflow topology$"):
        convert(raw)


@pytest.mark.parametrize(
    "args,raw",
    [
        ((), _SINGLE),
        (("secret",), _SINGLE),
        ((), _SINGLE.ljust(65537)),
        ((), b"secret"),
    ],
)
def test_cli(args: tuple[str, ...], raw: bytes) -> None:
    result = subprocess.run(
        [sys.executable, "-O", "-m", "tools.workflow_migrate", *args],
        input=raw,
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-16"},
        cwd=Path(__file__).resolve().parents[1],
        timeout=20,
    )
    if not args and raw == _SINGLE:
        document = json.dumps(convert(raw), sort_keys=True, separators=(",", ":"))
        assert (result.returncode, result.stdout, result.stderr) == (
            0,
            (document + "\n").encode(),
            b"",
        )
    else:
        assert (result.returncode, result.stdout, result.stderr) == (
            1,
            b"",
            b"Workflow migration failed\n",
        )
