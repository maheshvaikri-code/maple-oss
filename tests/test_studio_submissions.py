"""Disposable human review cannot grant authority over another draft or workspace."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any
from unittest.mock import Mock

import pytest

from maple.durable import DurableError
from tests._studio_submissions import Submissions
from tools._studio_directory import Conflict
from tools._studio_review import prepare_review

_TEXT = (
    '{"version":1,"name":"invoice","state":{},"inputs":[],'
    '"entry":"check","nodes":{"check":{"next":"__end__"}}}'
)


def _source(role: str) -> Any:
    source = Mock(role=role, _tenant="org", _workspace="west")
    source._operator.user = role
    source._changes.return_value.current.return_value = (1, (), ())
    return source


def _draft(text: str = _TEXT, version: str = "v1") -> dict[str, Any]:
    review = prepare_review(
        dict(op="prepare", text=text, version=version), "org", "west", 1
    )
    return dict(op="submit", text=text, version=version, sha256=review["sha256"])


def test_submission_tenant_role_and_policy() -> None:
    queue = Submissions("org", "west", "test-only")
    author, reviewer = _source("author"), _source("reviewer")
    body = _draft()
    for field in ("_tenant", "_workspace", "role"):
        other = _source("author")
        setattr(other, field, "elsewhere")
        with pytest.raises(DurableError):
            queue.request(other, body)
    with pytest.raises(DurableError):
        queue.request(reviewer, body)
    extras: list[dict[str, Any]] = [
        dict(text=_TEXT + " "),
        dict(version="v2"),
        dict(workspace="other"),
        dict(handler="external"),
        dict(sha256=[]),
    ]
    for extra in extras:
        with pytest.raises((ValueError, Conflict)):
            queue.request(author, {**body, **extra})
    assert queue.request(author, {})["items"] == []
    assert queue.request(author, body) == queue.request(author, body)
    with pytest.raises(Conflict):
        queue.request(author, _draft(_TEXT + " "))
    decision = dict(op="approve", sha256=body["sha256"], key="test-only")
    with pytest.raises(DurableError):
        queue.request(author, decision)
    with pytest.raises(DurableError):
        queue.request(reviewer, dict(decision, key="wrong"))
    reviewer._changes.return_value.current.return_value = (2, (), ())
    with pytest.raises(Conflict):
        queue.request(reviewer, decision)
    assert queue.request(reviewer, {})["items"][0]["state"] == "pending"
    assert "test-only" not in str(queue.request(author, {}))


def test_one_terminal_transition_and_exact_review() -> None:
    queue = Submissions("org", "west", "test-only")
    author, reviewer = _source("author"), _source("reviewer")
    body = _draft()
    queue.request(author, body)
    detail = queue.request(reviewer, dict(op="inspect", sha256=body["sha256"]))
    assert detail["text"] == _TEXT

    def reject(_: int) -> bool:
        try:
            queue.request(
                reviewer, dict(op="reject", sha256=body["sha256"], key="test-only")
            )
            return True
        except Conflict:
            return False

    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(reject, range(4))) == 1
    assert queue.request(author, {})["items"][0]["state"] == "rejected"
    second = _draft(version="v2")
    queue.request(author, second)
    queue.request(author, dict(op="withdraw", sha256=second["sha256"]))
    with pytest.raises(Conflict):
        queue.request(
            reviewer, dict(op="approve", sha256=second["sha256"], key="test-only")
        )
    assert len(queue.request(author, {})["items"]) == 2


def test_key_budget_and_queue_bound() -> None:
    queue = Submissions("org", "west", "test-only")
    author, reviewer = _source("author"), _source("reviewer")
    for i in range(32):
        queue.request(author, _draft(version=f"v{i}"))
    with pytest.raises(Conflict):
        queue.request(author, _draft(version="v33"))
    for key in ["wrong"] * 5 + ["test-only"]:
        with pytest.raises(DurableError):
            queue.request(
                reviewer, dict(op="approve", sha256=_draft()["sha256"], key=key)
            )
    assert {row["state"] for row in queue.request(author, {})["items"]} == {"pending"}


@pytest.mark.parametrize("pattern", ["linear", "conditional", "parallel"])
def test_approved_synthetic_graph_runs_once(pattern: str) -> None:
    import json

    graph = json.loads(_TEXT)
    if pattern == "conditional":
        graph["nodes"] = {
            "check": {
                "writes": ["choice"],
                "select": "choice",
                "routes": {"green": "pass", "red": "stop"},
            },
            "pass": {"next": "__end__"},
            "stop": {"next": "__end__"},
        }
        graph["state"] = {"choice": "string"}
    if pattern == "parallel":
        graph["nodes"] = {
            "check": {"fork": ["a", "b"], "join": "end"},
            "a": {},
            "b": {},
            "end": {"next": "__end__"},
        }
    queue = Submissions("org", "west", "test-only")
    author, reviewer = _source("author"), _source("reviewer")
    body = _draft(json.dumps(graph))
    queue.request(author, body)
    command = dict(op="approve", sha256=body["sha256"], key="test-only")

    def decide(_: int) -> bool:
        try:
            queue.request(reviewer, command)
            return True
        except Conflict:
            return False

    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(decide, range(4))) == 1
    item = queue.request(author, dict(op="inspect", sha256=body["sha256"]))
    assert item["state"] == "approved" and item["execution"] == "completed"
    assert "check" in item["nodes"]
    if pattern == "conditional":
        assert "pass" in item["nodes"] and "stop" not in item["nodes"]
    if pattern == "parallel":
        assert "end" in item["nodes"]
    queue.request(author, body)
    assert len(queue.request(author, {})["items"]) == 1


def test_unsafe_profile_cannot_submit() -> None:
    import json

    queue = Submissions("org", "west", "test-only")
    graph = json.loads(_TEXT)
    graph.update(state={"private": "string"}, inputs=["private"])
    body = _draft(json.dumps(graph))
    with pytest.raises(ValueError):
        queue.request(_source("author"), body)


def test_failed_execution_consumes_approval(monkeypatch: pytest.MonkeyPatch) -> None:
    from maple.autonomy.workflow import Workflow

    run = Mock(side_effect=RuntimeError("hidden"))
    monkeypatch.setattr(Workflow, "run", run)
    queue = Submissions("org", "west", "test-only")
    author, reviewer = _source("author"), _source("reviewer")
    body = _draft()
    queue.request(author, body)
    command = dict(op="approve", sha256=body["sha256"], key="test-only")
    queue.request(reviewer, command)
    with pytest.raises(Conflict):
        queue.request(reviewer, command)
    report = queue.request(author, {})
    assert report["items"][0]["execution"] == "failed"
    assert "hidden" not in str(report)
    run.assert_called_once()


@pytest.mark.parametrize(
    "variant", ["hybrid", "one-route", "duplicate-target", "unreachable"]
)
def test_only_editor_graph_shapes_are_admitted(variant: str) -> None:
    import json

    graph = json.loads(_TEXT)
    routes = {"green": "go", "red": "stop"}
    graph["state"] = {"choice": "string"}
    nodes = graph["nodes"] = {
        "check": {"writes": ["choice"], "select": "choice", "routes": routes},
        "go": {"next": "__end__"},
        "stop": {"next": "__end__"},
    }
    if variant == "hybrid":
        nodes.update(
            go={"fork": ["left", "right"], "join": "end"},
            left={},
            right={},
            end={"next": "__end__"},
        )
    elif variant == "one-route":
        del routes["red"]
        del nodes["stop"]
    elif variant == "duplicate-target":
        routes["red"] = "go"
        del nodes["stop"]
    else:
        nodes["hidden"] = {"next": "__end__"}
    queue = Submissions("org", "west", "test-only")
    author = _source("author")
    body = _draft(json.dumps(graph))
    with pytest.raises(ValueError):
        queue.request(author, body)
    assert queue.request(author, {})["items"] == []


def test_same_project_cannot_replay_review_between_environments() -> None:
    author, reviewer = _source("author"), _source("reviewer")
    other = _source("reviewer")
    author.lab_review_workspace = reviewer.lab_review_workspace = "staging--west"
    other.lab_review_workspace = "production--west"
    queue = Submissions("org", "west", "test-only", review_workspace="staging--west")

    def digest(scope: str) -> str:
        return prepare_review(
            dict(op="prepare", text=_TEXT, version="v1"), "org", scope, 1
        )["sha256"]

    production = digest(other.lab_review_workspace)
    staging = digest(author.lab_review_workspace)
    assert production != staging
    for wrong in (production, _draft()["sha256"]):
        with pytest.raises(Conflict):
            queue.request(author, dict(_draft(), sha256=wrong))
    assert queue.request(author, {})["items"] == []
    queue.request(author, dict(_draft(), sha256=staging))
    decision = dict(op="approve", sha256=staging, key="test-only")
    with pytest.raises(DurableError):
        queue.request(other, decision)
    with pytest.raises(Conflict):
        queue.request(reviewer, dict(decision, sha256=production))
    assert queue.request(author, {})["items"][0]["state"] == "pending"
    queue.request(reviewer, decision)
    assert queue.request(author, {})["items"][0]["execution"] == "completed"
