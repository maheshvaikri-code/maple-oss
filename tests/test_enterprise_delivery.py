"""Offline delivery boundary and reproducibility checks."""

from __future__ import annotations

import json
from dataclasses import replace
from importlib import metadata
from types import SimpleNamespace

import pytest

from maple import __version__
from maple.connect.local import local_operations
from tools import _enterprise_delivery as delivery


@pytest.mark.parametrize(
    "version,target",
    [("0.0.1", "maple.cli:main"), (__version__, "other:main"), (__version__, None)],
)
def test_installation_drift(
    monkeypatch: pytest.MonkeyPatch, version: str, target: str | None
) -> None:
    entries = (
        []
        if target is None
        else [metadata.EntryPoint(name="maple", value=target, group="console_scripts")]
    )
    monkeypatch.setattr(
        metadata,
        "distribution",
        lambda name: SimpleNamespace(version=version, entry_points=entries),
    )
    with pytest.raises(ValueError, match="metadata"):
        delivery.installation()


def test_source_only(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(name: str) -> None:
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, "distribution", missing)
    assert delivery.exercise()["installation"] == "source-only"


def test_connector_drift() -> None:
    operations = local_operations("/")
    first, *rest = operations
    for changed in [
        replace(first, approval=True),
        replace(first, approval=json.loads("0")),
        replace(first, credential="alias"),
        replace(first, fields=("id", "extra")),
        replace(first, name="custom.lookup"),
        rest[0],
    ]:
        with pytest.raises(ValueError):
            delivery.certify([changed, *rest])
    with pytest.raises(ValueError):
        delivery.certify(rest)
    assert delivery.certify(operations) == delivery.certify(operations[::-1])


@pytest.mark.parametrize(
    "override",
    [
        {"version": True},
        {"version": 2},
        {"condition": "go"},
        {"nodes": []},
        {"nodes": ["a", "a"]},
        {"nodes": ["a", 1]},
        {"nodes": ["a", "b", "c"]},
        {"nodes": ["a" * 64, "b"]},
        {"nodes": ["a"] * 33},
        {"edges": [["a", "b"], ["b", "a"]]},
        {"edges": [["a", "c"]]},
        {"edges": [["a", "b", "conditional"]]},
        {"edges": [["a", []]]},
        {"nodes": ["a", "b", "c"], "edges": [["a", "b"], ["b", "a"]]},
        {"nodes": ["a", "b", "c"], "edges": [["a", "b"], ["a", "c"]]},
        {"nodes": ["a", "b", "c"], "edges": [["a", "b"], ["c", "b"]]},
        {"edges": None},
        {"edges": []},
    ],
)
def test_reject_graph(override: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        delivery.migrate(
            dict(version=1, nodes=["a", "b"], edges=[["a", "b"]]) | override
        )


def test_translate_unordered_chain() -> None:
    graph = delivery.migrate(dict(version=1, nodes=["b", "a"], edges=[["a", "b"]]))
    result = graph.compile({"a": lambda ctx: {}, "b": lambda ctx: {}}).run({}).unwrap()
    assert result.completed_nodes == ["a", "b"]


def test_manifest_drift() -> None:
    files = {"installation": b"a", "connectors": b"b", "graph": b"c"}
    expected = delivery.manifest(files)
    delivery.verify(dict(reversed(list(files.items()))), expected)
    for invalid in [
        files | {"graph": b"changed"},
        files | {"other": b"x"},
        {"graph": b"c"},
        files | {"graph": b"x" * 65537},
    ]:
        with pytest.raises(ValueError):
            delivery.verify(invalid, expected)


def test_reproducible_delivery() -> None:
    result = delivery.exercise()
    assert result == delivery.exercise()
    assert result["nodes"] == 3
    assert result["connectors"] == 3
    assert len(str(result["manifest_sha256"])) == 64
