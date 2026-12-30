"""Exercise the private workspace through its in-memory request boundary."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any

import pytest

from tools._workspace_state import Conflict, Workspace

RUN = ("author", "thread", "run", "Question?", "Answer", "Handbook")
SUBMIT: dict[str, Any] = {
    "threadId": "thread",
    "revision": 1,
    "action": "submit",
    "draft": " Edited ",
}
APPROVE: dict[str, Any] = {"threadId": "thread", "revision": 2, "action": "approve"}


@pytest.fixture
def workspace() -> Workspace:
    workspace = Workspace()
    workspace.create(*RUN)
    return workspace


@pytest.mark.parametrize(
    "change",
    [
        {"role": "author"},
        {"action": "send"},
        {"action": []},
        {"threadId": []},
        {"threadId": ""},
        {"threadId": "a" * 65},
        {"revision": True},
        {"revision": 1.0},
        {"revision": "1"},
        {"revision": 0},
        {"revision": -1},
        {"draft": None},
        {"draft": "   "},
        {"draft": "a" * 1501},
        {"draft": "abc\x00"},
        {"draft": "\ud800"},
    ],
)
def test_invalid_submission_is_atomic(
    workspace: Workspace, change: dict[str, Any]
) -> None:
    before = workspace.state("author")
    with pytest.raises(ValueError):
        workspace.decide("author", SUBMIT | change)
    assert workspace.state("author") == before


def test_permissions_and_exact_decision_shape(workspace: Workspace) -> None:
    before = workspace.state("author")
    with pytest.raises(PermissionError):
        workspace.state("guest")
    with pytest.raises(PermissionError):
        workspace.create("reviewer", *RUN[1:])
    with pytest.raises(PermissionError):
        workspace.decide("reviewer", SUBMIT)
    with pytest.raises(ValueError):
        workspace.decide("author", dict(APPROVE, action="submit"))
    assert workspace.state("author") == before
    pending = workspace.decide("author", SUBMIT)
    with pytest.raises(PermissionError):
        workspace.decide("author", APPROVE)
    with pytest.raises(PermissionError):
        workspace.decide("guest", APPROVE)
    with pytest.raises(ValueError):
        workspace.decide("reviewer", dict(APPROVE, draft="Replacement"))
    assert workspace.state("author") == pending


def test_visibility_and_invalid_transitions(workspace: Workspace) -> None:
    miss = workspace.create("author", "other", "next", "Unknown?", "No match", "")
    assert miss["status"] == "miss"
    before = workspace.state("author")
    assert before["items"] == [miss, workspace.create(*RUN)]
    assert workspace.state("reviewer") == {"role": "reviewer", "items": []}
    for thread in ("other", "missing"):
        with pytest.raises(Conflict):
            workspace.decide("author", dict(SUBMIT, threadId=thread))
    with pytest.raises(Conflict):
        workspace.decide("reviewer", dict(APPROVE, revision=1))
    assert workspace.state("author") == before
    pending = workspace.decide("author", SUBMIT)
    assert workspace.state("reviewer")["items"] == pending["items"][1:]
    with pytest.raises(Conflict):
        workspace.decide("author", dict(SUBMIT, revision=2))
    assert workspace.state("author") == pending


def test_revise_reject_stale_approval_and_refresh(workspace: Workspace) -> None:
    original = workspace.create(*RUN)
    assert original == dict(
        threadId="thread",
        runId="run",
        question="Question?",
        draft="Answer",
        source="Handbook",
        status="draft",
        revision=1,
        receipt="",
    )
    pending = workspace.decide("author", SUBMIT)["items"][0]
    assert pending == dict(original, draft="Edited", status="pending", revision=2)
    rejected = workspace.decide("reviewer", dict(APPROVE, action="reject"))
    assert rejected == {
        "role": "reviewer",
        "items": [dict(pending, status="rejected", revision=3)],
    }
    draft = "é\n" + "x" * 1498
    revised = workspace.decide("author", dict(SUBMIT, draft=draft, revision=3))
    with pytest.raises(Conflict):
        workspace.decide("reviewer", APPROVE)
    assert workspace.state("author") == revised
    workspace.decide("reviewer", dict(APPROVE, revision=4))
    refreshed = workspace.state("author")["items"][0]
    assert refreshed["receipt"]
    assert refreshed == dict(
        pending,
        draft=draft,
        revision=5,
        status="completed",
        receipt=refreshed["receipt"],
    )
    with pytest.raises(Conflict):
        workspace.decide("reviewer", dict(APPROVE, revision=5))
    assert workspace.create(*RUN) == original
    assert workspace.state("author")["items"] == [refreshed]


def test_snapshot_isolation(workspace: Workspace) -> None:
    workspace.create(*RUN).clear()
    workspace.state("author")["items"][0].clear()
    workspace.decide("author", SUBMIT)["items"][0]["draft"] = "Replacement"
    assert workspace.decide("reviewer", APPROVE)["items"][0]["draft"] == "Edited"
    assert workspace.create(*RUN)["draft"] == "Answer"
    assert Workspace().state("author")["items"] == []


def test_reuse_and_replay_at_capacity(workspace: Workspace) -> None:
    original = workspace.create(*RUN)
    for index in range(49):
        workspace.create("author", f"t{index}", f"r{index}", *RUN[3:])
    before = workspace.state("author")
    assert len(before["items"]) == 50
    with pytest.raises(OverflowError):
        workspace.create("author", "new", "newrun", *RUN[3:])
    for field in range(1, len(RUN)):
        args = list(RUN)
        args[field] = "different"
        with pytest.raises(Conflict):
            workspace.create(*args)
    assert workspace.create(*RUN) == original
    assert workspace.state("author") == before


def test_concurrent_approval_records_one_receipt(workspace: Workspace) -> None:
    workspace.decide("author", SUBMIT)
    start = Barrier(4, timeout=5)

    def approve() -> dict[str, Any] | None:
        start.wait()
        try:
            return workspace.decide("reviewer", APPROVE)
        except Conflict:
            return None

    with ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(approve) for _ in range(4)]
        results = [job.result(timeout=5) for job in jobs]
    final = workspace.state("reviewer")
    assert final["items"][0]["receipt"]
    assert final["items"][0]["revision"] == 3
    assert results.count(final) == 1
    assert results.count(None) == 3
