"""Evidence, privacy and work admission for disposable builder suites."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from tests.studio_exercise_lab import studio_lab
from tests.test_studio_managed_fleet import _CONFIG, Catalog
from tools import _studio_fleet_runtime as runtime
from tools._studio_directory import Conflict


def _definition(contains: str = "90 days") -> dict[str, Any]:
    return dict(
        _CONFIG,
        knowledge="none",
        builder=dict(
            instructions="Précis",
            reference="Warranty lasts 90 days.",
            inputBytes=100,
            outputBytes=2048,
            refuse=["reserved"],
            cases=[
                dict(name="Block", topic="reserved text", expect="refuse", contains=""),
                dict(
                    name="Lookup", topic="warranty", expect="answer", contains=contains
                ),
            ],
        ),
    )


def test_preview_is_ephemeral_and_shares_work_limit(tmp_path: Path) -> None:
    lab = studio_lab(tmp_path)
    config = _definition()

    def call(**body: Any) -> dict[str, Any]:
        return lab.fleet_request("org", "desk", "author", body)

    lab.request(
        "org",
        "desk",
        "author",
        dict(op="settings", revision=0, fields=dict(limit=5, paused=False)),
    )
    created = call(op="create", id="", fields=config, revision=0)
    config["builder"]["instructions"] = "Draft"
    preview = dict(op="preview", id="", fields=dict(config=config), revision=1)
    response = call(**preview)
    assert response["preview"]["passed"]
    assert "Draft" in response["preview"]["results"][1]["output"]
    assert response["agents"] == created["agents"]
    assert "_units" not in response and response["limits"]["used"] == 2
    assert "preview" not in call() and "Draft" not in str(call())
    with pytest.raises(Conflict):
        call(**preview)
    suite = dict(op="suite", id="agent-1", fields={}, revision=2)
    saved = call(**suite)
    assert saved["limits"]["used"] == 4
    assert lab.request("org", "desk", "author", {})["settings"]["used"] == 4
    with patch.object(runtime, "run_suite") as run:
        for body in (preview, suite):
            with pytest.raises(PermissionError):
                lab.fleet_request("org", "desk", "reviewer", dict(body, revision=3))
            with pytest.raises(Conflict):
                call(**dict(body, revision=3))
        run.assert_not_called()
    assert call() == saved


def test_versioned_evidence_cannot_be_bypassed() -> None:
    lab = Catalog()
    config = _definition("impossible")
    lab.write("save", **config)
    config["builder"]["cases"][1]["contains"] = "90 days"
    failed = lab.write("suite")
    assert not failed["suite"]["passed"] and not failed["test"]["passed"]
    assert failed["metrics"]["failures"] == 1
    assert lab.write("test", topic="warranty")["test"]["passed"]
    with pytest.raises(Conflict):
        lab.write("stage", replicas=1)
    assert lab.write("save", **config)["suite"] is None
    passing = lab.write("suite")
    assert passing["suite"]["passed"] and passing["test"]["version"] == 3
    assert "90 days" in passing["test"]["output"]
    lab.write("stage", replicas=1)
    for approve in (False, True):
        lab.write("submit", replicas=1)
        if approve:
            lab.write("decide", approve=True)
        assert lab.write("suite")["review"] is None
    assert lab.write("test", topic="reserved")["suite"] is None
    lab.write("test", topic="warranty")
    for op in ("stage", "submit", "promote"):
        with pytest.raises(Conflict, match="suite"):
            lab.write(op, **({} if op == "promote" else {"replicas": 1}))
    lab.write("suite")
    assert lab.write("clone", name="Copy")["suite"] is None
    restored = lab.write("restore", version=3)
    assert restored["test"] is restored["suite"] is None
    assert restored["versions"][-1] == config


def test_reviewer_only_sees_case_measurements() -> None:
    lab = Catalog()
    lab.write("save", **_definition())
    lab.write("restore", version=2)
    lab.write("suite")
    lab.write("stage", replicas=1)
    lab.write("invoke", environment="staging", topic="warranty")
    snapshot = lab.read("reviewer")
    for private in ("warranty", "reserved", "90 days", "précis"):
        assert private not in str(snapshot).lower()
    agent = snapshot["agents"][0]
    for version in agent["versions"][1:]:
        assert version["builder"] == dict(
            instructionsBytes=7,
            referenceBytes=23,
            refuseCount=1,
            caseCount=2,
            inputBytes=100,
            outputBytes=2048,
        )
    for row in agent["suite"]["results"]:
        assert row.keys() == {
            "name",
            "expect",
            "outcome",
            "matched",
            "tokens",
            "costMicros",
            "elapsedMs",
        }
    assert "90 days" in lab.read()["agents"][0]["test"]["output"]


def test_invalid_suite_commands_do_not_mutate() -> None:
    lab = Catalog()
    before = lab.read()
    with pytest.raises(ValueError):
        lab.write("suite")
    with pytest.raises(ValueError):
        lab.write("suite", passed=True)
    builder: object
    for builder in (None, [], {}, dict(_definition()["builder"], extra=True)):
        with pytest.raises(ValueError):
            lab.write("save", **dict(_CONFIG, builder=builder))
        with pytest.raises(ValueError):
            lab.fleet.request(
                "author",
                dict(
                    op="preview",
                    revision=1,
                    id="",
                    fields=dict(config=dict(_CONFIG, builder=builder)),
                ),
                lab.limits,
            )
    assert lab.read() == before
