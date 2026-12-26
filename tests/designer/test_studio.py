# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Local designer contract, storage and synthetic replay."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from maple.designer.studio import DesignerError, Studio


@pytest.fixture
def document() -> dict[str, Any]:
    return {
        "graph": {
            "version": 1,
            "name": "order",
            "state": {"note": "string"},
            "inputs": ["note"],
            "entry": "send",
            "nodes": {"send": {"next": "__end__"}},
            "required_stages": ["node.enter"],
        },
        "policy": {
            "schema": 1,
            "revision": "r1",
            "tenant": "studio",
            "stages": ["node.enter"],
            "rules": [
                {
                    "id": "gate",
                    "stage": "node.enter",
                    "effect": "require_approval",
                    "target": "send",
                }
            ],
        },
        "effects": ["send"],
        "positions": {"send": [0, 5000]},
    }


@pytest.mark.parametrize("op", ["validate", "save", "simulate"])
def test_auditor_cannot_write(tmp_path: Path, op: str) -> None:
    studio = Studio(tmp_path / "store")
    with pytest.raises(DesignerError) as error:
        studio.request("auditor", {"op": op, "role": "editor"})
    assert error.value.forbidden
    assert studio.request("auditor", {"op": "list"}) == {
        "role": "auditor",
        "versions": [],
        "runs": [],
    }


@pytest.mark.parametrize(
    "path,value",
    [
        ("graph.nodes.send.next", "hidden"),
        ("graph.nodes.send.subgraph", {}),
        ("graph.nodes.extra", {"next": "__end__"}),
        ("graph.required_stages", ["node.exit"]),
        ("policy.rules", []),
        ("policy.tenant", "hidden"),
        ("policy.rules.0.target", "hidden"),
        ("policy.rules.0.when", {"key": "hidden", "op": "eq", "value": 1}),
        ("effects", ["send", "send"]),
        ("effects", ["hidden"]),
        ("positions.send", [True, 1]),
        ("positions.send", [0, 5001]),
        ("positions.hidden", [0, 0]),
        ("hidden", True),
    ],
)
def test_reject_before_write(
    tmp_path: Path, document: dict[str, Any], path: str, value: Any
) -> None:
    studio = Studio(tmp_path / "store")
    cursor: Any = document
    *parts, last = path.split(".")
    for part in parts:
        cursor = cursor[int(part) if part.isdigit() else part]
    cursor[last] = value
    with pytest.raises(DesignerError) as error:
        studio.request("editor", dict(op="save", base=0, document=document))
    assert "hidden" not in str(error.value)
    assert studio.request("editor", dict(op="list"))["versions"] == []


def test_cas_across_connections(tmp_path: Path, document: dict[str, Any]) -> None:
    path = tmp_path / "store"
    first, second = Studio(path), Studio(path)

    def save(studio: Studio) -> bool:
        try:
            studio.request("editor", dict(op="save", base=0, document=document))
        except DesignerError as error:
            assert "latest" in str(error)
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(save, [first, second])) == [False, True]
    assert first.request("editor", dict(op="list"))["versions"] == [
        dict(id=1, name="order")
    ]


def test_pinned_replay_and_history(tmp_path: Path, document: dict[str, Any]) -> None:
    path = tmp_path / "store"
    studio = Studio(path)
    assert studio.request("editor", dict(op="validate", document=document)) == {
        "valid": True
    }
    assert studio.request("editor", dict(op="save", document=document, base=0)) == {
        "version": 1
    }
    document["policy"]["rules"][0]["effect"] = "deny"
    assert studio.request("editor", dict(op="save", document=document, base=1)) == {
        "version": 2
    }
    assert studio.request("auditor", dict(op="diff", left=1, right=2)) == {
        "changes": [
            dict(path="/policy/rules/0/effect", before="require_approval", after="deny")
        ]
    }
    replay = dict(
        op="simulate",
        version=1,
        inputs={"note": "PRIVATE_FIXTURE"},
        outputs={},
        approve=True,
        fault=None,
    )
    run = studio.request("editor", replay)
    assert run["approvals"] == 1 and run["covered"] == ["send:__end__"]
    assert [item["effect"] for item in run["decisions"]] == ["require_approval"] * 2
    assert studio.request("editor", dict(replay, version=2))["blocked"] == [
        "node.enter"
    ]
    assert b"PRIVATE_FIXTURE" not in path.read_bytes()
    reopened = Studio(path)
    assert reopened.request("auditor", dict(op="run", id=1)) == run
    assert (
        reopened.request("auditor", dict(op="get", version=2))["document"] == document
    )
    assert [
        item["version"] for item in reopened.request("auditor", dict(op="list"))["runs"]
    ] == [2, 1]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"op": []},
        dict(op="list", role="editor"),
        dict(op="run", id=True),
        dict(op="get", version=2**80),
        dict(op="get", version=1),
    ],
)
def test_invalid_envelope(tmp_path: Path, body: dict[str, Any]) -> None:
    with pytest.raises(DesignerError):
        Studio(tmp_path / "store").request("editor", body)


def test_parallel_replay_and_limits(
    tmp_path: Path, document: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from maple.designer import studio

    monkeypatch.setattr(studio, "_MAX_RUNS", 1)
    monkeypatch.setattr(studio, "_MAX_VERSIONS", 1)
    service = Studio(tmp_path / "db")
    graph = document["graph"]
    graph["nodes"].update(split={"fork": ["a", "b"], "join": "send"}, a={}, b={})
    graph["entry"] = "split"
    service.request("editor", dict(op="save", document=document, base=0))
    with pytest.raises(DesignerError, match="history full"):
        service.request("editor", dict(op="save", document=document, base=1))
    request = dict(
        op="simulate",
        version=1,
        inputs={"note": "private"},
        outputs={},
        fault=None,
        approve=True,
    )
    patch: dict[str, Any]
    for patch in (dict(fault="unknown"), dict(approve=1), dict(outputs={"bad": {}})):
        with pytest.raises(DesignerError):
            service.request("editor", {**request, **patch})
    assert service.request("editor", dict(op="list"))["runs"] == []
    run = service.request("editor", request)
    assert run["covered"] == ["a:send", "b:send", "send:__end__", "split:a", "split:b"]
    with pytest.raises(DesignerError, match="history full"):
        service.request("editor", request)
    assert service.request("auditor", dict(op="run", id=1)) == run


def test_direct_request_rejects_non_json(
    tmp_path: Path, document: dict[str, Any]
) -> None:
    service = Studio(tmp_path / "db")
    document["positions"]["send"] = (1, 2)
    with pytest.raises(DesignerError):
        service.request("editor", dict(op="save", document=document, base=0))
