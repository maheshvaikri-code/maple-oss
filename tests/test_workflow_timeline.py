"""Exercise the public timeline contract on disposable, synthetic workflows."""

from __future__ import annotations

import os
import shutil
import sys
from typing import Any, Iterator
from unittest.mock import Mock

import pytest

from maple.autonomy.workflow import Workflow, WorkflowContext, WorkflowPause
from maple.durable import Database
from maple.timetravel import WorkflowTimeline, export_history
from tests import test_workspace_answer
from tests.time_travel_lab import cluster

server = test_workspace_answer.server

pytestmark = pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="requires unprivileged PostgreSQL lab",
)


@pytest.fixture
def db() -> Iterator[Database]:
    pytest.importorskip("pg8000")
    with cluster() as owner:
        WorkflowTimeline(owner, "red", "ops", role="archivist").install()
        yield owner


def register(db: Database, calls: list[str], revision: str = "v1") -> WorkflowTimeline:
    client = WorkflowTimeline(db, "red", "analyst", role="runner")

    def build(model: str) -> Workflow:
        graph = Workflow("quote")

        def price(ctx: WorkflowContext) -> dict[str, Any]:
            calls.append("price")
            return {"amount": ctx.state["units"] * 10}

        def propose(ctx: WorkflowContext) -> dict[str, Any]:
            calls.append(model)
            return {"proposal": f"{model}-{ctx.state['amount']}"}

        def review(ctx: WorkflowContext) -> dict[str, Any]:
            calls.append("review")
            if ctx.resume_value is None:
                raise WorkflowPause({"question": "Keep this quote?"})
            return {"decision": ctx.resume_value}

        for name, handler in (
            ("price", price),
            ("propose", propose),
            ("review", review),
        ):
            graph.add_node(name, handler).unwrap()
        graph.set_entry_point("price").unwrap()
        graph.add_edge("price", "propose").unwrap()
        graph.add_edge("propose", "review").unwrap()
        graph.add_edge("review").unwrap()
        return graph

    client.register(
        "quote",
        revision,
        build,
        models=("offline", "alternative"),
        editable=("amount",),
    )
    return client


def test_branch_and_answer_after_restart(db: Database) -> None:
    calls: list[str] = []
    runner = register(db, calls)
    initial = runner.run("quote", {"units": 2}, key="start")
    uid, digest = initial["id"], initial["digest"]
    assert calls == ["price", "offline", "review"]
    reader = WorkflowTimeline(db, "red", "viewer")
    assert reader.replay(uid, 1)["state"] == {"units": 2, "amount": 20}
    assert reader.get(uid)["payload"]["frames"][-1]["status"] == "interrupted"
    with pytest.raises(PermissionError):
        reader.rerun(uid, digest, 1, key="bad")
    with pytest.raises(PermissionError):
        runner.archive(uid)
    with pytest.raises(LookupError):
        WorkflowTimeline(db, "blue", "viewer").get(uid)
    with pytest.raises(ValueError):
        runner.fork(uid, digest, 1, {"decision": "approve"}, key="bad")
    with pytest.raises(ValueError):
        runner.rerun(uid, digest, 1, key="bad", model="arbitrary")
    with pytest.raises(RuntimeError):
        register(db, calls, "v2").rerun(uid, digest, 1, key="wrong")
    assert calls == ["price", "offline", "review"]
    fresh = register(db, calls)
    child = fresh.fork(uid, digest, 1, {"amount": 25}, model="alternative", key="fork")
    assert (
        fresh.fork(uid, digest, 1, {"amount": 25}, model="alternative", key="fork")
        == child
    )
    assert calls == ["price", "offline", "review", "alternative", "review"]
    assert child["payload"]["frames"][-1]["state"]["proposal"] == "alternative-25"
    assert fresh.compare(uid, child["id"])["changed"] == ["amount", "proposal"]
    first = fresh.resume(uid, digest, "decline", key="answer-one")
    second = fresh.resume(child["id"], child["digest"], "accept", key="answer-two")
    assert first["payload"]["frames"][-1]["state"]["decision"] == "decline"
    assert second["payload"]["frames"][-1]["state"]["decision"] == "accept"
    assert reader.get(uid) == initial
    assert reader.lookup("fork")["id"] == child["id"]
    assert len(reader.history()) == 4


def test_import_cannot_run_or_escalate(db: Database) -> None:
    runner = register(db, [])
    root = runner.run("quote", {"units": 5}, key="start")
    frames = root["payload"]["frames"]
    raw = export_history("red", "snapshot", frames, ("amount",))
    assert b"proposal" not in raw and b"Keep this quote" not in raw
    ops = WorkflowTimeline(db, "red", "ops", role="archivist")
    imported = ops.import_history(raw, ("amount",), key="import")
    uid, digest = imported["id"], imported["digest"]
    assert runner.replay(uid, 1)["state"] == {"amount": 50}
    with pytest.raises(PermissionError):
        runner.rerun(uid, digest, 1, key="forbidden")
    with pytest.raises(PermissionError):
        runner.import_history(raw, ("amount",), key="bad")
    ops.hold(uid, True)
    assert ops.sweep(0) == [root["id"]]
    with pytest.raises(LookupError):
        runner.get(root["id"])
    ops.restore(root["id"])
    assert runner.get(root["id"]) == root
    ops.hold(uid, False)
    ops.archive(uid)
    assert ops.get(uid, archived=True) == imported
    assert "archive" in {e["action"] for e in ops.audit()}


def test_unknown_execution_is_never_retried(db: Database) -> None:
    factory = Mock(side_effect=RuntimeError("host unavailable"))
    client = WorkflowTimeline(db, "red", "author", role="runner")
    client.register("failure", "v1", factory)
    for _ in range(2):
        with pytest.raises(RuntimeError):
            client.run("failure", {}, key="only-once")
    assert client.lookup("only-once")["pending"]
    factory.assert_called_once_with("offline")


def test_loopback_substitution(db: Database, server: dict[str, Any]) -> None:
    from tests.workflow_timeline_lab import trial

    assert trial(db, "qwen3-8b")["identicalRetry"]
    assert len(server["requests"]) == 1


def test_reference_sequence(db: Database) -> None:
    """Same checkpoint experiment as the isolated LangGraph reference."""
    from operator import add

    calls: list[str] = []

    def factory(model: str) -> Workflow:
        graph = Workflow("reference")

        def prepare(ctx: WorkflowContext) -> dict[str, Any]:
            calls.append("prepare")
            return {"amount": 20, "tags": ["old"]}

        def propose(ctx: WorkflowContext) -> dict[str, Any]:
            calls.append("propose")
            return {"proposal": str(ctx.state["amount"])}

        def review(ctx: WorkflowContext) -> dict[str, Any]:
            calls.append("review")
            if ctx.resume_value is None:
                raise WorkflowPause({"question": "Keep?"})
            return {"decision": ctx.resume_value}

        for fn in (prepare, propose, review):
            graph.add_node(fn.__name__, fn).unwrap()
        graph.set_entry_point("prepare").unwrap()
        graph.add_edge("prepare", "propose").unwrap()
        graph.add_edge("propose", "review").unwrap()
        graph.add_edge("review").unwrap()
        return graph

    runner = WorkflowTimeline(db, "red", "analyst", role="runner")
    runner.register(
        "reference",
        "v1",
        factory,
        editable=("amount", "tags"),
        reducers={"tags": add},
        routes=("prepare",),
    )
    root = runner.run("reference", {"tags": []}, key="start")
    uid, digest = root["id"], root["digest"]
    again = runner.rerun(uid, digest, 1, key="again")
    assert again["payload"]["frames"][-1]["status"] == "interrupted"
    child = runner.fork(
        uid, digest, 1, {"amount": 25, "tags": ["new"]}, as_node="prepare", key="update"
    )
    final = runner.resume(child["id"], child["digest"], "ok", key="confirm")
    frames = final["payload"]["frames"]
    assert frames[-1]["state"] == dict(
        amount=25, tags=["old", "new"], proposal="25", decision="ok"
    )
    assert runner.replay(uid, 1)["state"]["amount"] == 20
    runner.rerun(final["id"], final["digest"], len(frames) - 1, key="end")
    assert calls == [
        "prepare",
        "propose",
        "review",
        "propose",
        "review",
        "propose",
        "review",
        "review",
    ]


def test_policy_checks_before_execution(db: Database) -> None:
    calls: list[str] = []
    runner = register(db, calls)
    with pytest.raises(ValueError):
        runner.run("quote", {"units": float("nan")}, key="bad")
    with pytest.raises(ValueError):
        runner.register("quote", "v2", Mock())
    with pytest.raises(ValueError):
        runner.register("new", "v1", Mock(), reducers={"hidden": str})
    root = runner.run("quote", {"units": 3}, key="valid")
    uid, digest = root["id"], root["digest"]
    for index in (True, -1, 100):
        with pytest.raises(ValueError):
            runner.replay(uid, index)
    with pytest.raises(ValueError):
        runner.fork(uid, digest, 1, {"amount": 1}, as_node="review", key="bad")
    with pytest.raises(RuntimeError):
        runner.rerun(uid, "0" * 64, 1, key="bad")
    with pytest.raises(PermissionError):
        runner.history(archived=True)
    with pytest.raises(PermissionError):
        runner.lookup("valid", archived=True)
    with pytest.raises(PermissionError):
        runner.get(uid, archived=True)
    assert len(runner.history()) == 1
    assert calls == ["price", "offline", "review"]


def test_failed_model_is_recorded_once(db: Database, server: dict[str, Any]) -> None:
    from tools._workspace_answer import respond

    server["status"] = 503

    def factory(model: str) -> Workflow:
        graph = Workflow("outage")

        def infer(ctx: WorkflowContext) -> dict[str, str]:
            result = respond("red", "alice", "Can I return my order?", [], model=model)
            return {"draft": result[0]}

        graph.add_node("infer", infer).unwrap()
        graph.set_entry_point("infer").unwrap()
        graph.add_edge("infer").unwrap()
        return graph

    runner = WorkflowTimeline(db, "red", "analyst", role="runner")
    runner.register("outage", "v1", factory, models=("qwen3-8b",))
    failed = runner.run("outage", {}, key="unavailable", model="qwen3-8b")
    assert failed == runner.run("outage", {}, key="unavailable", model="qwen3-8b")
    frame = failed["payload"]["frames"][-1]
    assert frame["status"] == "failed"
    assert set(frame["error"]) == {"errorType"}
    with pytest.raises(ValueError):
        runner.rerun(failed["id"], failed["digest"], 1, key="retry")
    assert len(server["requests"]) == 1
