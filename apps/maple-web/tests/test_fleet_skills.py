"""Reviewed Fleet graph, Connect audit and Observe event contracts."""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import pytest
from fleet_runs import Runs
from fleet_skills import events, observe, registry

from maple.observe import Event
from tests.time_travel_lab import cluster


def test_registry_rejects_unreviewed_inputs_and_models() -> None:
    skills = registry()
    assert list(skills) == ["support", "escalation"]
    for spec in skills.values():
        with pytest.raises(ValueError):
            spec["factory"]("external")
        for topic, units in [
            ("file:///etc", 3),
            ("access", False),
            ([], 1),
            ("billing", 21),
        ]:
            with pytest.raises(ValueError):
                spec["validate"](dict(topic=topic, units=units))
        with pytest.raises(ValueError):
            spec["validate"](dict(topic="delivery", units=2, operation="arbitrary"))


@pytest.mark.parametrize(
    "skill,approved,outcome",
    [
        ("support", True, "reply"),
        ("escalation", False, "stopped"),
        ("escalation", True, "escalate"),
    ],
)
def test_registered_graph_connect_review_and_observe(
    skill: str, approved: bool, outcome: str
) -> None:
    with cluster() as db:
        runs = Runs(db, registry("team", "handler"))
        runs.install()
        with pytest.raises(ValueError):
            runs.submit("team", "user", skill, dict(topic="billing", units=19), "over")
        uid = runs.submit(
            "team", "user", skill, dict(topic="billing", units=18), "one"
        )["id"]
        with pytest.raises(PermissionError):
            Runs(db, registry("wrong")).advance("team", "first")
        assert runs.get("team", uid)["status"] == "queued"
        while runs.advance("team", "first"):
            pass
        review = runs.get("team", uid)
        assert review["status"] == "interrupted"
        assert observe("team", runs.history("team")) == dict(
            completed=0, failed=0, passed=0, tokens=100
        )
        state = review["frames"][-1]["state"]
        assert state["article"] == "B-101"
        audit = state["connect"]
        assert [row["event"] for row in audit] == ["start", "success"]
        assert audit[0]["request"] == audit[1]["request"]
        assert all(
            (row["tenant"], row["actor"], row["operation"])
            == ("team", "handler", "handbook.read")
            for row in audit
        )
        if skill == "escalation":
            assert state["queue"] == "accounts" and state["priority"] == "high"
        runs.decide("team", "reviewer", uid, review["digest"], approved, "two")
        while runs.advance("team", "second"):
            pass
        final = runs.get("team", uid)
        assert final["frames"][-1]["state"]["outcome"] == outcome
        history = runs.history("team")
        assert history[0]["approved"] is approved
        assert history[0]["score"] == 10000
        assert observe("team", history) == dict(
            completed=1, failed=0, passed=1, tokens=100
        )
        rows = events("team", history)
        assert rows == events("team", runs.history("team"))
        assert [Event.from_dict(row).kind for row in rows] == ["workflow", "eval"]
        assert all(row["trace_id"] == uid and row["tenant"] == "team" for row in rows)
        assert "billing" not in json.dumps(rows) and "handler" not in json.dumps(rows)
        assert all(row["prompt_tokens"] is None for row in rows)
        branch = runs.branch(
            "team",
            "user",
            uid,
            final["digest"],
            0,
            dict(topic="delivery", units=1),
            "three",
        )
        while runs.advance("team", "third"):
            pass
        fresh = runs.get("team", branch["id"])
        assert fresh["frames"][-1]["state"]["article"] == "D-304"
        assert fresh["decision"] is None and fresh["status"] == "interrupted"


def test_failed_execution_distinguished_from_low_score() -> None:
    failed: dict[str, Any] = dict(
        id=str(uuid4()), status="failed", timestamp_ms=1, tokens=20, workflow="support"
    )
    evaluated = dict(failed, id=str(uuid4()), status="completed", score=0)
    assert observe("team", [failed, evaluated]) == dict(
        completed=1, failed=1, passed=0, tokens=40
    )
    with pytest.raises(ValueError):
        events("team", [dict(evaluated, score=True)])
