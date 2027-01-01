"""Real two-role HTTP checks for managed agent qualification."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tests.test_management_studio import request
from tests.test_studio_ecosystem import serve, submit
from tests.test_studio_fleet_http import _CONFIG, _ROUTE, command, snapshot
from tools._studio_ecosystem import Lab

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private Studio lab")


def definition(expected: str = "90 days") -> dict[str, object]:
    return dict(
        _CONFIG,
        knowledge="none",
        builder=dict(
            instructions="Brief internal guidance",
            reference="Warranty lasts 90 days.",
            inputBytes=48,
            outputBytes=1024,
            refuse=["wire transfer"],
            cases=[
                dict(
                    name="Answer", topic="warranty", expect="answer", contains=expected
                ),
                dict(
                    name="Boundary", topic="wire transfer", expect="refuse", contains=""
                ),
                dict(name="Absent", topic="trains", expect="missing", contains=""),
                dict(name="Length", topic="a" * 49, expect="input_limit", contains=""),
            ],
        ),
    )


def test_qualify_exact_version(tmp_path: Path) -> None:
    lab = Lab(tmp_path, "org", "desk")
    with serve(lab) as host, serve(lab, "reviewer") as reviewer:
        for port in (host, reviewer):
            setattr(port.data, "lab_fleet", lab.fleet_request)
        preview = command("preview", 0, config=definition())
        assert request(reviewer, _ROUTE, preview)[0] == 403
        result = snapshot(host, preview)
        assert result["preview"]["passed"] and not result["agents"]
        assert result["limits"]["used"] == 4
        assert "preview" not in snapshot(host)
        assert request(host, _ROUTE, preview)[0] == 409
        created = snapshot(host, command("create", 1, "", **definition("999 days")))
        key = created["agents"][0]["id"]
        bad = snapshot(host, command("suite", 2, key))["agents"][0]["suite"]
        assert not bad["passed"] and not bad["results"][0]["matched"]
        snapshot(host, command("test", 3, key, topic="warranty"))
        assert request(host, _ROUTE, command("stage", 4, key, replicas=1))[0] == 409
        snapshot(host, command("save", 4, key, **definition()))
        assert request(host, _ROUTE, command("stage", 5, key, replicas=1))[0] == 409
        qualified = snapshot(host, command("suite", 5, key))["agents"][0]["suite"]
        assert qualified["passed"] and qualified["version"] == 2
        snapshot(host, command("stage", 6, key, replicas=1))
        snapshot(host, command("submit", 7, key, replicas=1))
        decision = snapshot(reviewer, command("decide", 8, key, approve=True))
        for private in (
            "999 days",
            "90 days",
            "wire transfer",
            "trains",
            "internal guidance",
        ):
            assert private not in json.dumps(decision)
        assert decision["agents"][0]["suite"]["results"][1]["matched"]
        snapshot(host, command("promote", 9, key))
        snapshot(host, command("save", 10, key, **_CONFIG))
        deployed = snapshot(
            host, command("invoke", 11, key, environment="release", topic="warranty")
        )
        last = deployed["agents"][0]["last"]
        assert last["version"] == 2 and "90 days" in last["output"]
        assert deployed["limits"]["used"] == 16


def test_one_budget_across_preview_and_saved_suite(tmp_path: Path) -> None:
    lab = Lab(tmp_path, "org", "desk")
    with serve(lab) as host:
        setattr(host.data, "lab_fleet", lab.fleet_request)
        submit(lab, 0, "settings", limit=4, paused=False)
        key = snapshot(host, command("create", 0, "", **definition()))["agents"][0][
            "id"
        ]
        commands = [
            command("suite", 1, key),
            command("preview", 1, config=definition()),
        ]
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda raw: request(host, _ROUTE, raw)[0], commands))
        assert sorted(codes) == [200, 409]
        before = snapshot(host)
        assert before["limits"]["used"] == 4
        assert request(host, _ROUTE, command("suite", 2, key))[0] == 409
        assert snapshot(host) == before
