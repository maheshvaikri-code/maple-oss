"""Reversible Studio controls through the same scoped lab and CLI."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from tests.studio_exercise_lab import studio_lab
from tests.test_management_studio import request
from tests.test_studio_ecosystem import serve, submit
from tools import studio_ecosystem as cli
from tools._studio_directory import Conflict
from tools._studio_ecosystem import Lab

_ROUTE = "/api/ecosystem"


@pytest.fixture
def lab(tmp_path: Path) -> Lab:
    return studio_lab(tmp_path)


def test_cli_and_invalid_requests_are_atomic(lab: Lab) -> None:
    with serve(lab) as host, serve(lab, "reviewer") as reviewer:
        before = cli.request(host.server_port, host.token, {})
        for op, fields in [
            ("feature", dict(name=[], enabled=True)),
            ("feature", dict(name="staging", enabled=1)),
            ("feature", dict(name="other", enabled=True)),
            ("schedule", dict(interval=True, jobs=2, paused=False)),
            ("schedule", dict(interval=1441, jobs=2, paused=False)),
            ("schedule", dict(interval=1, jobs=13, paused=False)),
            ("schedule", dict(interval=1, jobs=1, paused=0)),
            ("advance", dict(minute=3)),
            ("pool", dict(east=1, west=False)),
            ("pool", dict(east=5, west=2)),
            ("pool", dict(east=1)),
            ("workspace", dict(question="a", document="é" * 2049)),
            ("workspace", dict(question="/mcp book", document="book")),
            ("workspace", dict(question="a", document=" ")),
            ("bot", dict(question="é" * 257)),
            ("bot", dict(question=" ")),
            ("bot", dict(question="a", file="input.md")),
            ("web", dict(maxDays=True, budgetCents=1)),
            ("web", dict(maxDays=366, budgetCents=1)),
            ("web", dict(maxDays=1, budgetCents=1000001)),
            ("web", dict(maxDays=1, budgetCents=0)),
            ("network", dict(topic="unknown")),
            ("network", dict(topic="access", peer="other")),
        ]:
            raw = json.dumps(dict(op=op, fields=fields, revision=0)).encode()
            assert request(host, _ROUTE, raw)[0] == 400, op
        assert cli.request(host.server_port, host.token, {}) == before
        body = dict(op="pool", fields=dict(east=1, west=4), revision=0)
        raw = json.dumps(body).encode()
        assert request(reviewer, _ROUTE, raw)[0] == 403
        assert request(host, _ROUTE, raw, Origin="null")[0] == 403
        after = cli.request(host.server_port, host.token, body)
        assert after["controls"]["pool"] == body["fields"]
        assert request(host, _ROUTE, raw)[0] == 409
        assert cli.request(host.server_port, host.token, {}) == after
        assert "controls" not in cli.request(reviewer.server_port, reviewer.token, {})


def test_virtual_clock_capacity_pause_and_budget(lab: Lab) -> None:
    submit(lab, 0, "pool", east=1, west=1)
    manual = submit(lab, 1, "placement", slots=4, outage=False)["result"]["data"]
    assert manual["completed"] == 5 and len(manual["waves"]) == 3
    submit(lab, 2, "schedule", interval=1440, jobs=12, paused=True)
    with pytest.raises(Conflict):
        submit(lab, 3, "advance")
    submit(lab, 3, "schedule", interval=1440, jobs=12, paused=False)
    result = submit(lab, 4, "advance")["result"]["data"]
    assert result["completed"] == result["jobs"] == 12
    assert result["minute"] == 1440 and len(result["waves"]) == 6
    changed = submit(lab, 5, "schedule", interval=1, jobs=1, paused=False)
    assert changed["controls"]["schedule"]["next"] == 1441
    submit(lab, 6, "settings", limit=3, paused=True)
    with pytest.raises(Conflict):
        submit(lab, 7, "advance")
    submit(lab, 7, "settings", limit=3, paused=False)
    last = submit(lab, 8, "advance")
    assert last["settings"]["used"] == 3
    assert last["controls"]["schedule"] == dict(
        interval=1, jobs=1, minute=1441, next=1442, runs=2, paused=False
    )
    with pytest.raises(Conflict):
        submit(lab, 9, "advance")
    assert lab.request("org", "desk", "author", {}) == last


@pytest.mark.parametrize(
    "name,ops",
    [
        ("scheduling", ["placement", "pool", "schedule", "advance"]),
        ("applications", ["applications", "bot", "workspace", "web", "network"]),
        ("staging", ["deploy", "smoke"]),
    ],
)
def test_disabled_feature_and_reenable(lab: Lab, name: str, ops: list[str]) -> None:
    before = submit(lab, 0, "feature", name=name, enabled=False)
    assert not before["controls"]["features"][name]
    for op in ops:
        with pytest.raises(Conflict):
            submit(lab, 1, op)
    assert lab.request("org", "desk", "author", {}) == before
    assert submit(lab, 1, "feature", name=name, enabled=True)["controls"]["features"][
        name
    ]


def test_staging_revert_survives_disable(lab: Lab) -> None:
    submit(lab, 0, "run", topic="access")
    submit(lab, 1, "evaluate")
    submit(lab, 2, "deploy")
    submit(lab, 3, "feature", name="staging", enabled=False)
    assert submit(lab, 4, "revert")["deployment"]["active"] is None


def test_application_execution_and_optional_hosts(lab: Lab) -> None:
    with patch(
        "tools._studio_ecosystem.importlib.import_module", side_effect=ImportError
    ):
        with pytest.raises(Conflict):
            submit(lab, 0, "network", topic="access")
        with pytest.raises(Conflict):
            submit(lab, 0, "web", budgetCents=10000, maxDays=5)
        with pytest.raises(Conflict):
            submit(lab, 0, "bot", question="returns")
    result = submit(
        lab, 0, "workspace", question="returns", document="Synthetic returns policy"
    )
    assert result["result"]["data"] == dict(
        evidence="Synthetic returns policy", source="document.search"
    )
    revision = 1
    if importlib.util.find_spec("maple_bot"):
        result = submit(lab, revision, "bot", question="returns")
        assert "30 days" in result["result"]["data"]["answer"]
        revision += 1
    if importlib.util.find_spec("mesh_host"):
        for topic in ("access", "billing", "delivery"):
            result = submit(lab, revision, "network", topic=topic)
            assert result["result"]["data"] == dict(
                topic=topic, state="review", released=False
            )
            revision += 1
    if importlib.util.find_spec("delegation"):
        for budget, days, winner in [
            (10000, 5, 0),
            (12500, 2, 1),
            (5000, 1, None),
            (1000000, 365, 0),
        ]:
            result = submit(lab, revision, "web", budgetCents=budget, maxDays=days)
            assert result["result"]["data"] == dict(winner=winner)
            revision += 1
    assert result["settings"]["used"] == revision
    assert "Synthetic returns policy" not in str(result["audit"])
