"""Exercise the private two-port control plane and its actual runtime."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from maple.observe import Ledger
from tests.test_management_studio import request
from tests.test_studio_ecosystem import serve, submit
from tools._studio_ecosystem import Lab
from tools.management_studio import StudioServer

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private disposable lab")
_ROUTE = "/api/agent-harness"
_PROFILE = dict(
    name="Orders",
    strategy="balanced",
    dataset="missing_quote",
    maxDays=10,
    maxCost=1200,
    workers=3,
    tokenLimit=4096,
    contextBytes=512,
    maxSteps=12,
    tools=True,
)
_Row = dict[str, Any]


def encode(op: str, revision: int, **params: Any) -> bytes:
    return json.dumps(
        dict(op=op, revision=revision, key=str(uuid4()), **params)
    ).encode()


def read(port: StudioServer, command: bytes = b"{}") -> _Row:
    status, data = request(port, _ROUTE, command)
    assert status == 200, (status, data)
    reply = dict(json.loads(data))
    assert "_units" not in reply
    return reply


def test_disabled_unless_explicitly_bound(tmp_path: Path) -> None:
    with serve(Lab(tmp_path, "org", "desk")) as host:
        assert not read(host)["available"]
        assert request(host, _ROUTE, encode("save", 0, config=_PROFILE))[0] == 403


def test_cross_role_release_quota_and_conflicts(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "observe.db", "org")
    lab = Lab(tmp_path, "org", "desk", ledger=ledger)
    with serve(lab) as author, serve(lab, "reviewer") as reviewer:
        for port in (author, reviewer):
            setattr(port.data, "lab_harness", lab.harness_request)
        assert read(author)["definitions"] == []
        save = encode("save", 0, config=_PROFILE)
        assert request(author, _ROUTE, save, Origin="null")[0] == 403
        assert (
            request(author, _ROUTE, save, Authorization="Bearer " + reviewer.token)[0]
            == 403
        )
        assert request(reviewer, _ROUTE, save)[0] == 403
        assert request(author, _ROUTE, b"x" * 16385)[0] == 400
        assert request(author, _ROUTE, b'{"op":"save","op":"save"}')[0] == 400
        with pytest.raises(PermissionError):
            lab.harness_request("org", "other", "author", {})
        state = read(author, save)
        assert len(read(author, save)["definitions"]) == 1
        v2 = read(
            author, encode("save", state["revision"], config=dict(_PROFILE, maxDays=4))
        )
        assert [item["maxDays"] for item in v2["definitions"]] == [10, 4]
        state = read(
            author,
            encode(
                "submit",
                v2["revision"],
                name="Orders",
                version=1,
                goal="Compare suppliers for procurement",
            ),
        )
        uid = state["selected"]
        step = encode("step", state["revision"], id=uid)
        assert request(reviewer, _ROUTE, step)[0] == 403
        submit(lab, 0, "settings", limit=32, paused=True)
        assert request(author, _ROUTE, step)[0] == 409
        submit(lab, 1, "settings", limit=32, paused=False)
        with ThreadPoolExecutor(2) as pool:
            statuses = list(
                pool.map(
                    lambda _: request(
                        author, _ROUTE, encode("step", state["revision"], id=uid)
                    )[0],
                    range(2),
                )
            )
        assert sorted(statuses) == [200, 409]
        state = read(author)
        assert state["limits"]["used"] == 1
        assert state["runs"][0]["config"]["maxDays"] == 10
        assert state["runs"][0]["work"]["files"] == {}
        paused = read(author, encode("pause", state["revision"], id=uid))
        assert (
            request(author, _ROUTE, encode("step", paused["revision"], id=uid))[0]
            == 409
        )
        state = read(author, encode("resume", paused["revision"], id=uid))
        for _ in range(12):
            if state["runs"][0]["status"] != "queued":
                break
            command = encode("step", state["revision"], id=uid)
            state = read(author, command)
            assert read(author, command)["limits"] == state["limits"]
            assert state["runs"][0]["work"]["files"] == {}
        pending = state["runs"][0]
        assert pending["status"] == "review", pending
        assert pending["turns"] == state["limits"]["used"]
        assert pending["work"]["checks"] and all(
            c["passed"] for c in pending["work"]["checks"]
        )
        replay = json.dumps({"op": "replay", "id": uid}).encode()
        assert read(author, replay)["revision"] == state["revision"]
        assert read(author, replay)["runs"][0]["work"]["files"] == {}
        report = read(reviewer, replay)["runs"][0]["work"]["files"]["recommendation.md"]
        assert report and report not in str(state)
        rev = state["revision"]
        approve = encode("decide", rev, id=uid, approved=True)
        assert request(author, _ROUTE, approve)[0] == 403
        assert (
            request(reviewer, _ROUTE, encode("decide", rev - 1, id=uid, approved=True))[
                0
            ]
            == 409
        )
        read(reviewer, approve)
        completed = read(author, replay)
        assert completed["runs"][0]["work"]["files"]["recommendation.md"] == report
        assert completed["limits"] == state["limits"]
        child = read(
            author,
            encode(
                "branch", completed["revision"], id=uid, goal="Prefer fastest delivery"
            ),
        )
        assert child["selected"] != uid
        assert (
            child["runs"][0]["parent"] == uid and child["runs"][0]["status"] == "queued"
        )
        assert child["runs"][0]["work"]["files"] == {}
        cancelled = read(
            author, encode("cancel", child["revision"], id=child["selected"])
        )
        assert cancelled["runs"][0]["status"] == "cancelled"
        assert (
            lab.request("org", "desk", "author", {})["settings"]["used"]
            == pending["turns"]
        )
        trace = ledger.read()
        assert len(trace) == pending["turns"]
        assert all(event.trace_id == uid for event in trace)
        assert all(event.workflow == "agent-harness" for event in trace)
        assert "Compare suppliers" not in str(trace)
        assert "Beacon" not in str(trace)
        assert any(event.kind == "eval" and event.score_bp == 10000 for event in trace)


def test_failed_observation_preserves_commit_and_charge(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "small.db", "org", capacity=1)
    lab = Lab(tmp_path, "org", "desk", ledger=ledger)

    def send(data: bytes) -> _Row:
        return lab.harness_request("org", "desk", "author", json.loads(data))

    saved = send(encode("save", 0, config=_PROFILE))
    queued = send(
        encode(
            "submit",
            saved["revision"],
            name="Orders",
            version=1,
            goal="Compare suppliers",
        )
    )
    uid = queued["selected"]
    planned = send(encode("step", queued["revision"], id=uid))
    step = encode("step", planned["revision"], id=uid)
    worked = send(step)
    assert worked["observationGaps"] == 1 and worked["limits"]["used"] == 2
    assert worked["runs"][0]["turns"] == 2
    assert send(step) == worked


def test_lost_receipt_storage_keeps_reserved_work(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sqlite3

    from maple.agent_harness.workspace import HarnessWorkspace
    from tools._studio_directory import Conflict

    lab = Lab(tmp_path, "org", "desk")
    submit(lab, 0, "settings", limit=1, paused=False)

    def send(data: bytes) -> _Row:
        return lab.harness_request("org", "desk", "author", json.loads(data))

    saved = send(encode("save", 0, config=_PROFILE))
    queued = send(
        encode("submit", saved["revision"], name="Orders", version=1, goal="Compare")
    )
    step = encode("step", queued["revision"], id=queued["selected"])

    def disk_full(*args: Any, **kwargs: Any) -> None:
        raise sqlite3.OperationalError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(HarnessWorkspace, "_snapshot", disk_full)
        with pytest.raises(sqlite3.OperationalError):
            send(step)
    state = send(step)
    assert state["runs"][0]["status"] == "held"
    assert state["limits"]["used"] == 1
    another = send(
        encode(
            "submit", state["revision"], name="Orders", version=1, goal="Compare again"
        )
    )
    with pytest.raises(Conflict):
        send(encode("step", another["revision"], id=another["selected"]))
