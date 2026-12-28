"""Only final review evidence survives a disposable Studio session."""

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from maple.durable import DurableError
from tests._studio_submissions import Submissions
from tests.test_studio_submissions import _draft, _source
from tools._studio_directory import Conflict


def _queue(path: Path) -> Submissions:
    return Submissions("org", "west", "review-secret", receipts=path)


def test_permissions(tmp_path: Path) -> None:
    if os.name != "posix":
        with pytest.raises(ValueError):
            _queue(tmp_path)
        return
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    link = tmp_path / "link"
    link.symlink_to(root)
    with pytest.raises(ValueError):
        _queue(link)
    root.chmod(0o755)
    with pytest.raises(ValueError):
        _queue(root)
    assert not list(root.iterdir())


@pytest.mark.parametrize("action", ["approve", "reject", "withdraw"])
def test_review_evidence(tmp_path: Path, action: str) -> None:
    if os.name != "posix":
        with pytest.raises(ValueError):
            _queue(tmp_path)
        return
    tmp_path.chmod(0o700)
    queue = _queue(tmp_path)
    author, reviewer = _source("author"), _source("reviewer")
    draft = _draft()
    queue.request(author, draft)
    decision = dict(op=action, sha256=draft["sha256"])
    actor = author if action == "withdraw" else reviewer
    if action != "withdraw":
        with pytest.raises(DurableError):
            queue.request(reviewer, dict(decision, key="wrong"))
        decision["key"] = "review-secret"
    for field in ("_tenant", "_workspace", "role"):
        other = _source(actor.role)
        setattr(other, field, "foreign")
        with pytest.raises(DurableError):
            queue.request(other, decision)
    assert not list(tmp_path.iterdir())
    queue.request(actor, decision)
    with pytest.raises(Conflict):
        queue.request(actor, decision)
    (receipt,) = tmp_path.iterdir()
    assert receipt.stat().st_mode & 0o777 == 0o600
    raw = receipt.read_text()
    record = json.loads(raw)
    assert set(record) == {
        "schema",
        "scope",
        "sha256",
        "policy",
        "action",
        "role",
        "decided",
    }
    assert record["action"] == action and record["role"] == actor.role
    assert record["sha256"] == draft["sha256"]
    assert not any(
        s in raw for s in ("invoice", "review-secret", "org", "west", "execution")
    )
    fresh = _queue(tmp_path)
    assert fresh.request(author, {}) == {"items": []}
    with pytest.raises(Conflict):
        fresh.request(actor, decision)
    assert fresh.request(author, draft)["state"] == "pending"
    assert receipt.read_text() == raw


def test_archive_failure_prevents_dispatch(tmp_path: Path) -> None:
    if os.name != "posix":
        with pytest.raises(ValueError):
            _queue(tmp_path)
        return
    tmp_path.chmod(0o700)
    queue = _queue(tmp_path)
    draft = _draft()
    queue.request(_source("author"), draft)
    tmp_path.chmod(0o755)
    with patch("tests._studio_submissions._compile") as compile_graph:
        with pytest.raises(Conflict):
            queue.request(
                _source("reviewer"),
                dict(op="approve", sha256=draft["sha256"], key="review-secret"),
            )
        compile_graph.return_value.run.assert_not_called()
    assert not list(tmp_path.iterdir())


def test_uncertain_sync_cannot_reopen_review(tmp_path: Path) -> None:
    if os.name != "posix":
        with pytest.raises(ValueError):
            _queue(tmp_path)
        return
    tmp_path.chmod(0o700)
    queue = _queue(tmp_path)
    draft = _draft()
    queue.request(_source("author"), draft)
    reviewer = _source("reviewer")
    decision = dict(op="approve", sha256=draft["sha256"], key="review-secret")
    reviewer._operator.user = "author"
    with pytest.raises(DurableError):
        queue.request(reviewer, decision)
    reviewer._operator.user = "reviewer"
    with patch("tests._studio_submissions._compile") as compile_graph:
        with patch("os.fsync", side_effect=OSError("private storage details")):
            with pytest.raises(Conflict):
                queue.request(reviewer, decision)
        with pytest.raises(Conflict):
            queue.request(reviewer, decision)
        compile_graph.return_value.run.assert_not_called()
    assert queue.request(reviewer, {})["items"][0]["state"] == "unresolved"


def test_post_publication_error_blocks_execution(tmp_path: Path) -> None:
    if os.name != "posix":
        with pytest.raises(ValueError):
            _queue(tmp_path)
        return
    tmp_path.chmod(0o700)
    queue = _queue(tmp_path)
    draft = _draft()
    queue.request(_source("author"), draft)
    decision = dict(op="approve", sha256=draft["sha256"], key="review-secret")
    with patch("tests._studio_submissions._compile") as compile_graph:
        with patch("os.fsync", side_effect=[None, OSError()]):
            with pytest.raises(Conflict):
                queue.request(_source("reviewer"), decision)
        (receipt,) = tmp_path.iterdir()
        assert json.loads(receipt.read_bytes())["sha256"] == draft["sha256"]
        with pytest.raises(Conflict):
            queue.request(_source("reviewer"), decision)
        compile_graph.return_value.run.assert_not_called()
