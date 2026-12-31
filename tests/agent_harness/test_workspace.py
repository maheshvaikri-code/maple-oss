"""Claim, replay and release boundaries for a private disposable workspace."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from typing import Any
from uuid import uuid4

import pytest

from maple.agent_harness.workspace import HarnessWorkspace, WorkspaceConflict

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private POSIX store")
CONFIG = dict(
    name="Pricing",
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


@pytest.fixture
def ws(tmp_path: Path) -> HarnessWorkspace:
    tmp_path.chmod(0o700)
    return HarnessWorkspace(tmp_path / "lab.db")


def command(ws: HarnessWorkspace, op: str, **args: Any) -> dict[str, Any]:
    return dict(
        op=op, key=str(uuid4()), revision=ws.request("author", {})["revision"], **args
    )


def write(ws: HarnessWorkspace, op: str, **args: Any) -> dict[str, Any]:
    return ws.request(
        "reviewer" if op == "decide" else "author", command(ws, op, **args)
    )


def start(ws: HarnessWorkspace, **changes: Any) -> str:
    write(ws, "save", config=dict(CONFIG, **changes))
    return str(
        write(ws, "submit", name="Pricing", version=1, goal="Find a supplier")[
            "selected"
        ]
    )


@pytest.mark.parametrize(
    "change",
    [
        {"key": "x"},
        {"key": None},
        {"revision": False},
        {"revision": -1},
        {"role": "author"},
        {"op": []},
        {"config": {}},
        {"config": dict(CONFIG, tools=1)},
        {"config": dict(CONFIG, maxSteps=True)},
        {"config": dict(CONFIG, name="X\n")},
        {"config": dict(CONFIG, workers=4)},
        {"config": dict(CONFIG, contextBytes=127)},
        {"config": dict(CONFIG, dataset=[])},
        {"config": dict(CONFIG, version=1)},
        {"config": dict(CONFIG, strategy="bribe")},
    ],
)
def test_invalid_no_writes(ws: HarnessWorkspace, change: dict[str, Any]) -> None:
    before = ws.request("author", {})
    with pytest.raises(ValueError):
        ws.request("author", {**command(ws, "save", config=CONFIG), **change})
    assert ws.request("author", {}) == before


def test_role_revision_and_replay(ws: HarnessWorkspace) -> None:
    save = command(ws, "save", config=CONFIG)
    for role in ["reviewer", "admin"]:
        with pytest.raises(PermissionError):
            ws.request(role, save)
    assert ws.request("author", save)["revision"] == 1
    with pytest.raises(WorkspaceConflict):
        ws.request("author", dict(save, key=str(uuid4())))
    with pytest.raises(WorkspaceConflict):
        ws.request("author", dict(save, revision=1))
    second = write(ws, "save", config=dict(CONFIG, maxDays=1))
    assert ws.request("author", save) == second
    assert [item["version"] for item in second["definitions"]] == [1, 2]
    for goal in [" ", "é" * 257, "\u0000", "\ud800", 42]:
        with pytest.raises(ValueError):
            write(ws, "submit", name="Pricing", version=1, goal=goal)
    assert ws.request("reviewer", {}) == second
    run = write(ws, "submit", name="Pricing", version=1, goal="é" * 256)["runs"][0]
    uid = run["id"]
    assert run["config"] == dict(CONFIG, version=1)
    assert run["work"]["files"] == {}
    with pytest.raises(WorkspaceConflict):
        ws.request("author", command(ws, "step", id=uid), allow_step=False)
    assert write(ws, "pause", id=uid)["runs"][0]["status"] == "paused"
    with pytest.raises(WorkspaceConflict):
        write(ws, "step", id=uid)
    write(ws, "resume", id=uid)
    cancelled = write(ws, "cancel", id=uid)
    assert [event["message"] for event in cancelled["runs"][0]["events"]] == [
        "queued",
        "paused",
        "queued",
        "cancelled",
    ]
    with pytest.raises(WorkspaceConflict):
        write(ws, "resume", id=uid)
    with pytest.raises(WorkspaceConflict):
        write(ws, "branch", id=uid, goal="another")


def result() -> dict[str, Any]:
    return dict(
        status="review",
        tokens=12,
        events=[dict(kind="tool", message="ok")],
        work=dict(
            files={"quote.txt": "withheld"},
            plan=[dict(name="Plan", status="done", extra="private")],
            checks=[dict(name="Valid", passed=True, extra="private")],
            summary="Ready",
            hidden="private",
        ),
    )


@pytest.mark.parametrize("approved", [True, False])
def test_claim_and_release(
    ws: HarnessWorkspace, monkeypatch: pytest.MonkeyPatch, approved: bool
) -> None:
    uid = start(ws)
    step = command(ws, "step", id=uid)
    entering, leave = Event(), Event()

    def advance(run: dict[str, Any]) -> dict[str, Any]:
        assert run["work"] == {} and run["turns"] == 0 and run["status"] == "queued"
        entering.set()
        assert leave.wait(5)
        return result()

    monkeypatch.setattr("maple.agent_harness.workspace._advance", advance)
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(ws.request, "author", step)
        try:
            assert entering.wait(5)
            duplicate = ws.request("author", step)
            assert (
                duplicate["_units"] == 0 and duplicate["runs"][0]["status"] == "running"
            )
            with pytest.raises(WorkspaceConflict):
                write(ws, "step", id=uid)
        finally:
            leave.set()
        first = future.result()
    assert first["_units"] == 1 and first["runs"][0]["spent"] == 12
    assert "withheld" not in json.dumps(first) and "private" not in json.dumps(first)
    assert ws.request("author", step, allow_step=False) == dict(first, _units=0)
    review = ws.request("reviewer", dict(op="replay", id=uid))
    assert "withheld" in json.dumps(review) and "private" not in json.dumps(review)
    decision = command(ws, "decide", id=uid, approved=approved)
    with pytest.raises(PermissionError):
        ws.request("author", decision)
    with pytest.raises(ValueError):
        ws.request("reviewer", dict(decision, approved=1))
    final = ws.request("reviewer", decision)
    assert final["runs"][0]["status"] == ("completed" if approved else "denied")
    assert ("withheld" in json.dumps(ws.request("author", {}))) is approved
    assert ws.request("reviewer", decision) == final
    with pytest.raises(WorkspaceConflict):
        write(ws, "decide", id=uid, approved=not approved)
    if approved:
        child = write(ws, "branch", id=uid, goal="Second")["runs"][0]
        assert child["parent"] == uid and child["work"]["files"] == {}
        assert child["status"] == "queued" and child["spent"] == 0


@pytest.mark.parametrize(
    "fault", ["interrupted", "exception", "tokens", "path", "status", "checks"]
)
def test_uncertain_never_redispatched(
    ws: HarnessWorkspace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    uid = start(ws)
    step = command(ws, "step", id=uid)

    def advance(run: dict[str, Any]) -> dict[str, Any]:
        run["goal"] = "private"
        if fault == "interrupted":
            raise KeyboardInterrupt
        if fault == "exception":
            raise RuntimeError("private")
        value = result()
        if fault == "path":
            value["work"]["files"] = {"../escape": "private"}
        elif fault == "checks":
            value["work"]["checks"][0]["passed"] = 1
        else:
            value[fault] = 5000
        return value

    monkeypatch.setattr("maple.agent_harness.workspace._advance", advance)
    if fault == "interrupted":
        with pytest.raises(KeyboardInterrupt):
            ws.request("author", step)
    else:
        assert ws.request("author", step)["_units"] == 1
    reopened = HarnessWorkspace(tmp_path / "lab.db")
    replay = reopened.request("author", step)
    assert replay["runs"][0]["status"] == "held" and replay["_units"] == 0
    assert "private" not in json.dumps(replay)
    with pytest.raises(WorkspaceConflict):
        write(reopened, "step", id=uid)


def test_capped_history(ws: HarnessWorkspace) -> None:
    uid = start(ws)
    for _ in range(24):
        write(ws, "submit", name="Pricing", version=1, goal="Find another supplier")
    recent = ws.request("author", {})
    assert len(recent["runs"]) == 24 and uid not in json.dumps(recent)
    old = ws.request("author", dict(op="replay", id=uid))
    assert old["selected"] == uid == old["runs"][-1]["id"] and len(old["runs"]) == 24
    assert recent == ws.request("author", {})


def test_reopened_live_mission(ws: HarnessWorkspace, tmp_path: Path) -> None:
    uid = start(ws)
    for _ in range(12):
        ws = HarnessWorkspace(tmp_path / "lab.db")
        response = write(ws, "step", id=uid)
        run = response["runs"][0]
        assert response["_units"] == 1
        assert run["work"]["files"] == {}
        if run["status"] != "queued":
            break
    assert run["status"] == "review"
    assert {"worker", "tool", "replan", "evaluation"} <= {
        event["kind"] for event in run["events"]
    }
    assert run["spent"] <= CONFIG["tokenLimit"]
    review = ws.request("reviewer", dict(op="replay", id=uid))
    files = review["runs"][0]["work"]["files"]
    assert "recommendation.md" in files
    write(ws, "decide", id=uid, approved=True)
    assert ws.request("author", {})["runs"][0]["work"]["files"] == files


def test_exit_after_durable_claim(ws: HarnessWorkspace, tmp_path: Path) -> None:
    uid = start(ws)
    step = command(ws, "step", id=uid)
    path = tmp_path / "lab.db"
    script = """
import json, os, sys
from pathlib import Path
from maple.agent_harness import workspace
workspace._advance = lambda run: os._exit(71)
workspace.HarnessWorkspace(Path(sys.argv[1])).request("author",json.loads(sys.argv[2]))
"""
    child = subprocess.run(
        [sys.executable, "-c", script, str(path), json.dumps(step)], timeout=10
    )
    assert child.returncode == 71
    reopened = HarnessWorkspace(path)
    snapshot = reopened.request("author", {})
    assert snapshot["runs"][0]["status"] == "held"
    assert snapshot["runs"][0]["events"][-1]["message"] == "held"
    assert reopened.request("author", step) == dict(snapshot, selected=uid)
    for op in ["step", "resume", "cancel"]:
        with pytest.raises(WorkspaceConflict):
            write(reopened, op, id=uid)
    assert reopened.request("author", {}) == snapshot


def test_empty_replay(ws: HarnessWorkspace) -> None:
    invalid_ids: list[object] = ["", None, [], "x" * 32, uuid4().hex]
    for uid in invalid_ids:
        with pytest.raises(ValueError):
            ws.request("author", dict(op="replay", id=uid))
    assert ws.request("author", {})["revision"] == 0


def test_long_control_history(ws: HarnessWorkspace) -> None:
    uid = start(ws)
    for _ in range(64):
        write(ws, "pause", id=uid)
        write(ws, "resume", id=uid)
    events = ws.request("author", {})["runs"][0]["events"]
    assert len(events) == 128 and events[0]["kind"] == "history"
    assert events[-1]["message"] == "queued"


@pytest.mark.parametrize("allow", [False, True])
def test_tool_review_is_single_use_and_separate_from_release(
    ws: HarnessWorkspace, allow: bool
) -> None:
    uid = start(ws, reviewTools=True)
    for _ in range(2):
        state = write(ws, "step", id=uid)
    pending = state["runs"][0]
    assert pending["status"] == "permission"
    assert not any(e["kind"] == "tool" for e in pending["events"])
    operation = command(ws, "authorize", id=uid, approved=allow)
    with pytest.raises(PermissionError):
        ws.request("author", operation)
    with pytest.raises(WorkspaceConflict):
        write(ws, "step", id=uid)
    with pytest.raises(WorkspaceConflict):
        write(ws, "decide", id=uid, approved=True)
    result = ws.request("reviewer", operation)
    assert result["runs"][0]["work"]["files"] == {}
    if not allow:
        assert result["runs"][0]["status"] == "denied"
        with pytest.raises(WorkspaceConflict):
            write(ws, "step", id=uid)
        return
    assert result["runs"][0]["status"] == "queued"
    state = write(ws, "step", id=uid)
    assert ws.request("reviewer", operation)["revision"] == state["revision"]
    with pytest.raises(WorkspaceConflict):
        ws.request("reviewer", command(ws, "authorize", id=uid, approved=True))
    while state["runs"][0]["status"] == "queued":
        state = write(ws, "step", id=uid)
    awaiting = state["runs"][0]
    assert awaiting["status"] == "review" and not awaiting["work"]["files"]
    assert (
        sum("MCP archive.quote verified" in e["message"] for e in awaiting["events"])
        == 1
    )
    released = write(ws, "decide", id=uid, approved=True)
    assert "approved" in released["runs"][0]["work"]["summary"]
    child = write(ws, "branch", id=uid, goal="Compare prices")["selected"]
    write(ws, "step", id=child)
    assert write(ws, "step", id=child)["runs"][0]["status"] == "permission"


def test_custom_quote_documents_pin_both_versions(ws: HarnessWorkspace) -> None:
    quotes = {"Atlas": [700, 2], "Beacon": [850, 9], "Cedar": [1150, 3]}
    uid = start(ws, dataset="custom", quotes=quotes)
    quotes["Atlas"] = [1400, 2]
    saved = write(ws, "save", config=dict(CONFIG, dataset="custom", quotes=quotes))
    assert saved["definitions"][0]["quotes"]["Atlas"] == [700, 2]
    second = write(ws, "submit", name="Pricing", version=2, goal="Find a supplier")[
        "selected"
    ]
    for target, winner in [(uid, "Atlas"), (second, "Beacon")]:
        for _ in range(4):
            write(ws, "step", id=target)
        run = next(r for r in ws.request("reviewer", {})["runs"] if r["id"] == target)
        assert run["status"] == "review"
        assert run["work"]["files"]["recommendation.md"].startswith(
            "# Recommendation — " + winner
        )
        assert (
            json.loads(run["work"]["files"]["quotes.json"]) == run["config"]["quotes"]
        )


@pytest.mark.parametrize(
    "value", [None, [], [True, 2], [450, 0], [500, 31], [100001, 1], ["x", 1]]
)
def test_refuse_invalid_quote(ws: HarnessWorkspace, value: Any) -> None:
    with pytest.raises(ValueError):
        start(
            ws,
            dataset="custom",
            quotes={"Atlas": value, "Beacon": [10, 2], "Cedar": [20, 3]},
        )
    assert ws.request("author", {})["revision"] == 0


def test_quotes_frozen_before_persistence(
    ws: HarnessWorkspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    from maple.agent_harness import workspace

    quotes = {"Atlas": [600, 5], "Beacon": [850, 9], "Cedar": [1150, 3]}
    original = workspace._apply

    def mutate(db: Any, body: dict[str, Any]) -> str:
        quotes["Atlas"][0] = -10
        quotes["Beacon"] = [1, 31]
        return original(db, body)

    monkeypatch.setattr(workspace, "_apply", mutate)
    config = dict(CONFIG, dataset="custom", quotes=quotes)
    saved = write(ws, "save", config=config)["definitions"][0]
    assert saved["quotes"]["Atlas"] == [600, 5]
    assert saved["quotes"]["Beacon"] == [850, 9]
