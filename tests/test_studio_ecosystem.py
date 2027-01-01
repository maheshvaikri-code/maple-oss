"""Exercise the scoped Studio authority, offline providers and individual CLI."""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from threading import Thread
from typing import Any, Iterator
from unittest.mock import Mock, patch

import pytest

from maple.observe import Ledger
from tests.test_management_studio import request
from tools import studio_ecosystem as cli
from tools._studio_data import StudioData
from tools._studio_directory import Conflict
from tools._studio_ecosystem import Lab
from tools.management_studio import StudioServer

pytestmark = pytest.mark.skipif(
    os.name != "posix", reason="disposable private Studio lab"
)
_ROUTE = "/api/ecosystem"


@contextmanager
def serve(lab: Lab | None, role: str = "author") -> Iterator[StudioServer]:
    source = Mock(spec=StudioData, role=role, _tenant="org", _workspace="desk")
    if lab:
        source.lab_ecosystem = lab.request
    with StudioServer(source) as host:
        thread = Thread(target=host.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield host
        finally:
            host.shutdown()
            thread.join(3)
            assert not thread.is_alive()


def test_scoped_http_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lab = Lab(tmp_path, "org", "desk")
    body = dict(op="remember", revision=0, fields={"text": "private synthetic note"})
    raw = json.dumps(body).encode()
    with serve(lab) as host, serve(lab, "reviewer") as reviewer, serve(
        None
    ) as ordinary:
        for invalid in [
            {"Origin": "null"},
            {"Authorization": "Bearer " + reviewer.token},
            {"Host": "wrong"},
        ]:
            assert request(host, _ROUTE, raw, **invalid)[0] == 403
        for other in (ordinary, reviewer):
            assert request(other, _ROUTE, raw)[0] == 403
        normal = cli.request(ordinary.server_port, ordinary.token, {})
        assert not normal["lab"] and not any(x["panel"] for x in normal["components"])
        for value in (
            raw + b"x",
            b'{"op":1,"op":2}',
            b'{"role":"author"}',
            b"x" * 16385,
        ):
            assert request(host, _ROUTE, value)[0] == 400
        result = cli.request(host.server_port, host.token, body)
        assert result["revision"] == 1 and len(result["components"]) == 50
        assert request(host, _ROUTE, raw)[0] == 409
        status, report = request(reviewer, _ROUTE)
        assert status == 200 and b"private synthetic" not in report
        assert json.loads(report)["audit"][0]["op"] == "remember"
        with patch.object(
            sys,
            "argv",
            ["studio", "--port", str(host.server_port), "--component", "agents-sdk"],
        ), patch.object(cli.getpass, "getpass", return_value=host.token):
            cli.main()
        out = capsys.readouterr().out
        assert json.loads(out)["panel"] == "intelligence" and host.token not in out


def submit(host: Lab, revision: int, op: str, **fields: Any) -> dict[str, Any]:
    return host.request(
        "org", "desk", "author", dict(revision=revision, op=op, fields=fields)
    )


def test_parallel_compare_and_swap(tmp_path: Path) -> None:
    host = Lab(tmp_path, "org", "desk")

    def race(_: int) -> bool:
        try:
            submit(host, 0, "remember", text="one note")
        except Conflict:
            return False
        return True

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(race, range(24))) == 1
    assert host.request("org", "desk", "author", {})["intelligence"]["memory"] == [
        "one note"
    ]
    for args in [
        ("other", "desk", "author"),
        ("org", "other", "author"),
        ("org", "desk", "reader"),
    ]:
        with pytest.raises(PermissionError):
            host.request(args[0], args[1], args[2], {})


def test_limits_and_bad_inputs(tmp_path: Path) -> None:
    host = Lab(tmp_path, "org", "desk")
    for body in [
        {"op": "run", "fields": {"topic": "access"}, "revision": False},
        {"op": "branch", "fields": {"budget": 800}, "revision": 0, "tenant": "x"},
        {"op": "bad", "fields": {}, "revision": 0},
    ]:
        with pytest.raises(ValueError):
            host.request("org", "desk", "author", body)
    for limit in (True, 0, 129, "4"):
        with pytest.raises(ValueError):
            submit(host, 0, "settings", limit=limit, paused=False)
    submit(host, 0, "settings", limit=1, paused=True)
    with pytest.raises(Conflict):
        submit(host, 1, "protocol")
    submit(host, 1, "settings", limit=1, paused=False)
    assert submit(host, 2, "protocol")["result"]["data"]["reply"] == "ACK"
    with pytest.raises(Conflict):
        submit(host, 3, "run", topic="access")
    assert submit(host, 3, "settings", limit=5, paused=False)["settings"]["used"] == 1


def test_offline_deployment_and_content_free_observe(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "events", "org")
    host = Lab(tmp_path, "org", "desk", ledger=ledger)
    with pytest.raises(ValueError):
        submit(host, 0, "deploy")
    submit(host, 0, "remember", text="access private-note")
    trial = submit(host, 1, "run", topic="access")["result"]["data"]
    assert "private-note" in trial["output"]
    assert submit(host, 2, "evaluate")["result"]["data"]["passed"]
    model, score = ledger.read()
    assert model.trace_id == score.trace_id and score.score_bp == 10000
    assert "private-note" not in str(ledger.read())
    assert submit(host, 3, "deploy")["deployment"]["active"]["revision"] == 3
    submit(
        host,
        4,
        "configure",
        name="Other",
        pattern="critic",
        model="detailed",
        tool="disabled",
    )
    assert submit(host, 5, "smoke")["result"]["data"]["revision"] == 3
    submit(host, 6, "run", topic="access")
    assert not submit(host, 7, "evaluate")["result"]["data"]["passed"]
    with pytest.raises(ValueError):
        submit(host, 8, "deploy")
    assert submit(host, 8, "revert")["deployment"]["active"] is None


def test_local_workloads(tmp_path: Path) -> None:
    host = Lab(tmp_path, "org", "desk")
    apps = submit(host, 0, "applications")["result"]["data"]
    assert apps["workspace"]["source"] == "document.search"
    if apps["network"]["available"]:
        assert apps["network"]["state"] == "review" and not apps["network"]["released"]
    if apps["bot"]["available"]:
        assert "30 days" in apps["bot"]["answer"]
    result = submit(host, 1, "placement", slots=3, outage=True)["result"]["data"]
    assert result["completed"] == 5 and result["quarantine"] == ["east"]
    assert all(len(wave) <= 3 for wave in result["waves"])
    assert all("east" not in w.values() for w in result["waves"][1:])
    result = submit(host, 2, "connectors")["result"]["data"]
    assert {"whatsapp.send", "telegram.send"} <= set(result["channels"])


def test_full_journal_preserves_discovery_and_bounded_review(tmp_path: Path) -> None:
    host = Lab(tmp_path, "org", "desk")
    for n in range(256):
        submit(host, n, "search", query="access")
    before = host.request("org", "desk", "reviewer", {})
    assert [row["revision"] for row in before["audit"]] == list(range(256, 224, -1))
    with pytest.raises(Conflict):
        submit(host, 256, "search", query="access")
    assert host.request("org", "desk", "reviewer", {}) == before
    assert len(host.request("org", "desk", "author", {})["components"]) == 50
