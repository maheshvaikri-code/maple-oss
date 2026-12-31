"""Offline Studio intelligence exercises use the real synchronous SDK."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools._studio_intelligence import Intelligence


@pytest.mark.parametrize(
    "op, fields",
    [
        ("unknown", {}),
        ("configure", {"name": "Ada"}),
        (
            "configure",
            dict(name="../x", model="concise", pattern="critic", tool="enabled"),
        ),
        (
            "configure",
            dict(name="Ada", model="remote", pattern="critic", tool="enabled"),
        ),
        ("configure", dict(name="Ada", model="concise", pattern="run", tool="enabled")),
        ("configure", dict(name="Ada", model="concise", pattern="critic", tool=True)),
        ("prompt", {"template": "{topic.__class__}"}),
        ("prompt", {"template": "{topic:200000000}"}),
        ("prompt", {"template": "{topic} {topic}"}),
        ("prompt", {"template": "{{topic}}"}),
        ("prompt", {"template": "{topic} {secret}"}),
        ("prompt", {"template": "{topic}" + "x" * 250}),
        ("rollback", {"revision": True}),
        ("rollback", {"revision": 2}),
        ("ingest", dict(source="../file", format="text", text="abc")),
        ("ingest", dict(source="doc", format="json", text='{"x":1,"x":2}')),
        ("ingest", dict(source="doc", format="csv", text="a,b\n1")),
        ("ingest", dict(source="doc", format="xml", text="abc")),
        ("ingest", dict(source="doc", format="text", text="a" * 4097)),
        ("search", {"query": []}),
        ("remember", {"text": "é" * 257}),
        ("remember", {"text": "test", "path": "/tmp"}),
        ("recall", {"query": "\x00"}),
        ("run", {"topic": "  "}),
        ("run", {"topic": "a" * 129}),
    ],
)
def test_bad_input_has_no_effect(tmp_path: Path, op: str, fields: dict) -> None:
    lab = Intelligence(tmp_path)
    before = lab.snapshot()
    files = {path: path.read_bytes() for path in tmp_path.iterdir()}
    with pytest.raises(ValueError):
        lab.apply(op, fields)
    assert lab.snapshot() == before
    assert {path: path.read_bytes() for path in tmp_path.iterdir()} == files


def test_seeded_run_and_revision_rollback(tmp_path: Path) -> None:
    lab = Intelligence(tmp_path)
    before = lab.apply("run", {"topic": "access"})
    assert "expiry date" in before["output"]
    assert "Review access" in before["output"]
    assert before["sources"] == ["access-guide#1"]
    assert before["steps"] == 2
    assert 0 < before["tokens"] <= 2048
    assert lab.apply("prompt", {"template": "Verify {topic}"})["active"] == 2
    assert "Verify access" in lab.apply("run", {"topic": "access"})["output"]
    assert lab.apply("rollback", {"revision": 1})["prompts"][-1] == "Verify {topic}"
    assert before == lab.apply("run", {"topic": "access"})


@pytest.mark.parametrize(
    "format_name, text",
    [
        ("text", "Orchids need light."),
        ("csv", "name,need\nOrchids,light"),
        ("json", '{"Orchids":"light"}'),
    ],
)
def test_grounding_and_session_restore(
    tmp_path: Path, format_name: str, text: str
) -> None:
    lab = Intelligence(tmp_path)
    doc = dict(source="garden", format=format_name, text=text)
    lab.apply("ingest", doc)
    with pytest.raises(ValueError):
        lab.apply("ingest", doc)
    assert lab.snapshot()["sources"].count("garden") == 1
    assert (
        lab.apply("search", {"query": "orchids"})["hits"][0]["citation"] == "garden#1"
    )
    lab.apply("remember", {"text": "Orchids need water"})
    result = lab.apply("run", {"topic": "orchids"})
    assert "light" in result["output"] and "water" in result["output"]
    assert result["sources"] == ["garden#1"]
    assert str(tmp_path) not in json.dumps(result)
    assert Intelligence(tmp_path).apply("recall", {"query": "orchids"})["memory"] == [
        "Orchids need water"
    ]
    assert Intelligence(tmp_path / "other").snapshot()["memory"] == []


@pytest.mark.parametrize(
    "pattern, marker",
    [("planner", "1."), ("critic", "Check"), ("researcher", "Evidence")],
)
def test_configured_execution(tmp_path: Path, pattern: str, marker: str) -> None:
    lab = Intelligence(tmp_path)
    config = dict(name="Fern", model="detailed", pattern=pattern, tool="enabled")
    lab.apply("configure", config)
    lab.apply("remember", {"text": "access pass"})
    result = lab.apply("run", {"topic": "access"})
    assert marker in result["output"] and "Fern" in result["output"]
    assert "access pass" in result["output"]
    assert "lookup" in result["trace"]
    lab.apply("configure", dict(config, model="concise"))
    assert lab.apply("run", {"topic": "access"})["output"] != result["output"]
    lab.apply("configure", dict(config, tool="disabled"))
    assert lab.snapshot()["tools"] == []
    restricted = lab.apply("run", {"topic": "access"})
    assert restricted["steps"] == 1 and restricted["sources"] == []
    assert "lookup" not in restricted["trace"]
    assert "expiry" not in restricted["output"] and "pass" not in restricted["output"]


def test_limits_and_detached_snapshot(tmp_path: Path) -> None:
    lab = Intelligence(tmp_path)
    for index in range(15):
        lab.apply("ingest", dict(source=f"doc{index}", format="text", text="garden"))
    snapshot = lab.snapshot()
    snapshot["config"]["name"] = "Changed"
    snapshot["sources"].clear()
    with pytest.raises(ValueError):
        lab.apply("ingest", dict(source="overflow", format="text", text="garden"))
    assert len(lab.snapshot()["sources"]) == 16
    assert lab.snapshot()["config"]["name"] == "Scout"
    for index in range(65):
        lab.apply("remember", {"text": f"note {index}"})
    assert lab.snapshot()["memory"] == [f"note {i}" for i in range(1, 65)]
    assert "No matching evidence" in lab.apply("run", {"topic": "absent"})["output"]
