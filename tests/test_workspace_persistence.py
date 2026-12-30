"""Durable private Workspace acceptance tests."""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

import pytest

from tools._workspace_state import Conflict, Workspace

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX store")
FIRST = ("author", "thread", "a", "Unknown?", "No match", "")
NEXT = ("author", "thread", "b", "Returns?", "Original", "Returns", "a")
SUBMIT = dict(threadId="thread", revision=2, action="submit", draft="Edited")


def test_reopen_preserves_history_visibility_and_exact_replay(tmp_path: Path) -> None:
    with closing(Workspace(tmp_path)) as workspace:
        first = workspace.create(*FIRST)
        second = workspace.create(*NEXT)
        assert second["history"] == [
            dict(runId="a", question="Unknown?", draft="No match", source="")
        ]
        second["history"][0].clear()
        workspace.decide("author", SUBMIT)["items"][0]["history"].clear()
    with closing(Workspace(tmp_path)) as workspace:
        pending = workspace.state("reviewer")["items"][0]
        assert pending["draft"] == "Edited" and "history" not in pending
        with pytest.raises(Conflict):
            workspace.create(*FIRST[:2], "c", *FIRST[3:], "b")
        completed = workspace.decide(
            "reviewer", dict(threadId="thread", revision=3, action="approve")
        )
        assert completed["items"][0]["receipt"]
    with closing(Workspace(tmp_path)) as workspace:
        assert workspace.state("reviewer") == completed
        assert workspace.create(*FIRST) == first
        replay = workspace.create(*NEXT)
        assert replay["draft"] == "Original" and replay["revision"] == 2
        assert replay["history"][0]["draft"] == "No match"
        with pytest.raises(Conflict):
            workspace.create(*NEXT[:-1])


def test_competing_followups_and_bounds(tmp_path: Path) -> None:
    with closing(Workspace(tmp_path)) as workspace:
        workspace.create(*FIRST)
        start = Barrier(2, timeout=5)

        def follow(run: str) -> bool:
            start.wait()
            try:
                workspace.create("author", "thread", run, *NEXT[3:])
                return True
            except Conflict:
                return False

        with ThreadPoolExecutor(2) as pool:
            assert sum(pool.map(follow, ["b", "c"])) == 1
        item = workspace.state("author")["items"][0]
        for revision in range(3, 9):
            item = workspace.create(
                "author", "thread", str(revision), *NEXT[3:6], item["runId"]
            )
            assert item["revision"] == revision
            assert len(item["history"]) == revision - 1
        with pytest.raises(OverflowError):
            workspace.create("author", "thread", "9", *NEXT[3:6], "8")
        with pytest.raises(Conflict):
            workspace.create("author", "other", "a", *FIRST[3:])


def test_single_writer_unsafe_paths_corruption(tmp_path: Path) -> None:
    tmp_path.chmod(0o755)
    with pytest.raises(OSError):
        Workspace(tmp_path)
    tmp_path.chmod(0o700)
    with closing(Workspace(tmp_path)) as workspace:
        with pytest.raises(OSError):
            Workspace(tmp_path)
        workspace.create(*FIRST)
    path = tmp_path / "workspace.json"
    path.chmod(0o644)
    with pytest.raises(OSError):
        Workspace(tmp_path)
    path.chmod(0o600)
    path.write_bytes(path.read_bytes().replace(b"Unknown", b"Changed"))
    with pytest.raises(ValueError):
        Workspace(tmp_path)
    path.rename(tmp_path / ".workspace.tmp")
    path.symlink_to(".workspace.tmp")
    with pytest.raises(OSError):
        Workspace(tmp_path)


def test_failed_replace_leaves_prior_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("failed replace")

    with closing(Workspace(tmp_path)) as workspace:
        workspace.create(*FIRST)
        before = workspace.state("author")
        monkeypatch.setattr(os, "replace", fail)
        with pytest.raises(OSError):
            workspace.create(*NEXT)
        assert workspace.state("author") == before
    with closing(Workspace(tmp_path)) as workspace:
        assert workspace.state("author") == before


def test_live_tampering_and_invalid_review_state(tmp_path: Path) -> None:
    path = tmp_path / "workspace.json"
    with closing(Workspace(tmp_path)) as workspace:
        workspace.create(*FIRST)
        body = json.loads(path.read_bytes())
        body["threads"]["thread"].update(status="completed", receipt="0" * 32)
        body["sha256"] = hashlib.sha256(
            json.dumps(body["threads"]).encode()
        ).hexdigest()
        altered = json.dumps(body).encode()
        path.write_bytes(altered)
        with pytest.raises(OSError):
            workspace.state("author")
        with pytest.raises(OSError):
            workspace.create(*NEXT)
        assert path.read_bytes() == altered
    with pytest.raises(ValueError, match="invalid review state"):
        Workspace(tmp_path)


def test_rejected_revision_remains_editable_but_cannot_continue(tmp_path: Path) -> None:
    with closing(Workspace(tmp_path)) as workspace:
        workspace.create(*FIRST)
        workspace.create(*NEXT)
        workspace.decide("author", SUBMIT)
        workspace.decide(
            "reviewer", dict(threadId="thread", revision=3, action="reject")
        )
    with closing(Workspace(tmp_path)) as workspace:
        with pytest.raises(Conflict):
            workspace.create("author", "thread", "c", *NEXT[3:6], "b")
        revised = workspace.decide("author", dict(SUBMIT, revision=4, draft="Revised"))
        assert revised["items"][0]["revision"] == 5
        assert workspace.state("reviewer")["items"][0]["draft"] == "Revised"
