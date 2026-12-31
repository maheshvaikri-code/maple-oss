"""In-process managed agents exercise actual SDK bindings."""

from __future__ import annotations

import pytest

from tools._studio_fleet_runtime import execute, validate

BASE = dict(
    name="Scout",
    pattern="researcher",
    model="concise",
    tool="lookup",
    skill="summarize",
    knowledge="access",
    memory="session",
    guardrail="citations",
    prompt="Review {topic}",
)


@pytest.mark.parametrize(
    "change",
    [
        {"name": "_bad"},
        {"name": "a" * 65},
        {"model": "remote"},
        {"tool": []},
        {"pattern": "swarm"},
        {"skill": "custom"},
        {"knowledge": "url"},
        {"memory": True},
        {"guardrail": "off"},
        {"endpoint": "remote"},
        {"prompt": "{topic.__class__}"},
        {"prompt": "{topic}{topic}"},
        {"prompt": "{{topic}}"},
        {"prompt": "{topic}" + "é" * 125},
    ],
)
def test_reject_untrusted_config(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        validate({**BASE, **change})


@pytest.mark.parametrize("topic", ["", "  ", "x\0", "é" * 65, "\ud800"])
def test_reject_invalid_topic(topic: str) -> None:
    with pytest.raises(ValueError):
        execute(BASE, topic, [])


def test_session_is_read_only_and_optional() -> None:
    memory = ["prior case"]
    run = execute(BASE, "access", memory)
    assert run["passed"] and run["elapsedMs"] >= 0
    assert run["costMicros"] == run["tokens"] > 0
    for phrase in ("Review access", "access-guide#1", "expiry date", "prior case"):
        assert phrase in run["output"]
    assert (
        "prior case"
        not in execute(dict(BASE, memory="off"), "access", memory)["output"]
    )
    assert memory == ["prior case"]


def test_no_forged_citations_or_unsafe_tool_dispatch() -> None:
    for change, topic in [
        ({}, "unrelated"),
        ({"knowledge": "none"}, "access"),
        ({"tool": "none"}, "[access-guide#1]"),
    ]:
        run = execute({**BASE, **change}, topic, [])
        assert not run["passed"] and "citation" in run["reason"].lower()
        assert run["tokens"] > 0 and not run["output"]
    for prompt, topic in [("Review {topic}", "UNSAFE"), ("Delete {topic}", "access")]:
        run = execute(dict(BASE, prompt=prompt, guardrail="standard"), topic, [])
        assert not run["passed"] and run["costMicros"] > 0
        assert "lookup" not in run["trace"] and not run["output"]


def test_skills_models_patterns_and_inventory() -> None:
    plan = execute(
        dict(
            BASE,
            pattern="planner",
            knowledge="returns",
            skill="checklist",
            model="detailed",
            prompt="Inspect {topic}",
        ),
        "returns",
        [],
    )
    assert plan["passed"]
    for phrase in ("1.", "Inspect returns", "[ ]", "returns-guide#1", "owner"):
        assert phrase in plan["output"]
    stock = execute(dict(BASE, tool="inventory", pattern="critic"), "sample", [])
    assert stock["passed"] and "Sample in stock" in stock["output"]
    assert "Review evidence" in stock["output"] and "inventory" in stock["trace"]
    free = execute(
        dict(BASE, tool="none", guardrail="standard", prompt="x" * 249 + "{topic}"),
        "é" * 64,
        [],
    )
    assert free["passed"] and "owner" not in free["output"]


def test_history_bounds_and_missing_fields() -> None:
    with pytest.raises(ValueError):
        validate({})
    assert execute(BASE, "access", ["é" * 64] * 4)["passed"]
    for history in [["case"] * 5, ["é" * 65]]:
        with pytest.raises(ValueError):
            execute(BASE, "access", history)
