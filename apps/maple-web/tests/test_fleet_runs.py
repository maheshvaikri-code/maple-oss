"""Fleet queue integration checks on a private PostgreSQL instance."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any, Iterator
from uuid import uuid4

import pytest
from fleet_runs import Runs

from maple.autonomy.workflow import Workflow, WorkflowContext, WorkflowPause
from maple.durable import Database
from maple.timetravel import WorkflowTimeline
from tests.time_travel_lab import cluster

Record = dict[str, Any]
INPUT = {"topic": "access", "units": 3}


@pytest.fixture(scope="module")
def db() -> Iterator[Database]:
    with cluster() as owner:
        Runs(owner, {}).install()
        yield owner


@pytest.fixture
def tenant() -> str:
    return str(uuid4())


def registry(calls: list[str]) -> dict[str, Record]:
    def validate(data: Record) -> None:
        if (
            data.keys() != INPUT.keys()
            or type(data["units"]) is not int
            or not 1 <= data["units"] <= 20
            or data["topic"] not in ("access", "delivery")
        ):
            raise ValueError("invalid data")

    def factory(model: str) -> Workflow:
        assert model == "offline"
        graph = Workflow("ticket")

        def prepare(ctx: WorkflowContext) -> Record:
            calls.append("prepare")
            return {"amount": ctx.state["units"] * 10}

        def review(ctx: WorkflowContext) -> Record:
            calls.append("review")
            if ctx.resume_value is None:
                raise WorkflowPause({"question": "Approve?"})
            return {"approved": ctx.resume_value}

        def finish(ctx: WorkflowContext) -> Record:
            calls.append("finish")
            return {"result": "done" if ctx.state["approved"] else "blocked"}

        graph.add_node("prepare", prepare).unwrap()
        graph.add_node("review", review).unwrap()
        graph.add_node("finish", finish).unwrap()
        graph.set_entry_point("prepare").unwrap()
        graph.add_edge("prepare", "review").unwrap()
        graph.add_edge("review", "finish").unwrap()
        graph.add_edge("finish").unwrap()
        return graph

    return {
        "ticket": dict(
            factory=factory,
            revision="v1",
            validate=validate,
            editable=("units", "topic"),
            cost=lambda data: data["units"] * 10,
            budget=100,
        )
    }


def test_invalid_submission_no_writes(db: Database, tenant: str) -> None:
    runs = Runs(db, registry([]))
    for invalid in (
        {},
        dict(INPUT, units=True),
        dict(INPUT, units=11),
        dict(INPUT, code="run"),
    ):
        with pytest.raises(ValueError):
            runs.submit(tenant, "runner", "ticket", invalid, "one")
    with pytest.raises(ValueError):
        runs.submit(tenant, "runner", "unregistered", INPUT, "one")
    assert runs.history(tenant) == []
    assert runs.context(tenant, "runner") == {}
    assert runs.advance(tenant, "worker") is None


@pytest.mark.parametrize("answer", [True, False])
def test_restart_review_branch(db: Database, tenant: str, answer: bool) -> None:
    calls: list[str] = []
    runs = Runs(db, registry(calls))
    job = runs.submit(tenant, "runner", "ticket", INPUT, "one")
    uid = job["id"]
    assert job["tokens"] == 30 and job["status"] == "queued"
    assert calls == []
    assert runs.context(tenant, "runner") == INPUT
    assert runs.context(tenant, "someone") == {}
    with pytest.raises(LookupError):
        runs.get("other", uid)
    assert runs.advance(tenant, "worker")
    assert calls == ["prepare"]
    partial = runs.get(tenant, uid)
    assert partial["status"] == "running"
    runs = Runs(db, registry(calls))
    assert runs.advance(tenant, "worker2")
    review = runs.get(tenant, uid)
    assert review["status"] == "interrupted"
    assert review["decision"] is None
    assert [step["worker"] for step in review["segments"]] == ["worker", "worker2"]
    assert review["frames"][-1]["interrupt_payload"] == {"question": "Approve?"}
    assert runs.advance(tenant, "worker") is None
    digest = review["digest"]
    with pytest.raises(PermissionError):
        runs.decide(tenant, "runner", uid, digest, answer, "two")
    with pytest.raises(RuntimeError):
        runs.decide(tenant, "other", uid, partial["digest"], answer, "two")
    with pytest.raises(ValueError):
        invalid_approval: Any = 1
        runs.decide(tenant, "other", uid, digest, invalid_approval, "two")
    assert runs.get(tenant, uid) == review
    queued = runs.decide(tenant, "other", uid, digest, answer, "two")
    assert queued == runs.decide(tenant, "other", uid, digest, answer, "two")
    with pytest.raises(RuntimeError):
        runs.decide(tenant, "other", uid, digest, not answer, "two")
    with pytest.raises(RuntimeError):
        runs.decide(tenant, "another", uid, digest, not answer, "three")
    assert runs.advance(tenant, "third")
    assert runs.advance(tenant, "fourth")
    assert calls == ["prepare", "review", "review", "finish"]
    final = runs.get(tenant, uid)
    assert final["status"] == "completed"
    assert final["decision"] == dict(actor="other", approved=answer, digest=digest)
    assert final["frames"][-1]["state"]["result"] == ("done" if answer else "blocked")
    assert final["branchable"] == [0]
    digest = final["digest"]
    invalid_branches: list[tuple[int, Record]] = [
        (True, {}),
        (1, {"units": 4}),
        (0, {"approved": True}),
        (0, {"units": 11}),
        (-1, {}),
    ]
    for index, changes in invalid_branches:
        with pytest.raises(ValueError):
            runs.branch(tenant, "runner", uid, digest, index, changes, "branch")
    child = runs.branch(tenant, "runner", uid, digest, 0, {"units": 5}, "branch")
    assert child == runs.branch(
        tenant, "runner", uid, digest, 0, {"units": 5}, "branch"
    )
    assert child["parent"] == uid and child["tokens"] == 50
    assert runs.get(tenant, uid) == final
    assert runs.advance(tenant, "fifth")
    assert runs.advance(tenant, "sixth")
    fork = runs.get(tenant, child["id"])
    assert fork["status"] == "interrupted"
    assert fork["frames"][-1]["state"]["amount"] == 50
    assert runs.context(tenant, "runner") == dict(INPUT, units=5)
    assert len(runs.history(tenant)) == 2


def test_racing_claims_and_requests(db: Database, tenant: str) -> None:
    calls: list[str] = []
    runs = Runs(db, registry(calls))
    barrier = Barrier(4, timeout=5)

    def submit(_: int) -> Record:
        barrier.wait()
        return runs.submit(tenant, "runner", "ticket", INPUT, "same")

    def claim(index: int) -> Record | None:
        barrier.wait()
        return runs.advance(tenant, str(index))

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = {job["id"] for job in pool.map(submit, range(4))}
        assert len(ids) == 1
        with pytest.raises(RuntimeError):
            runs.submit(tenant, "runner", "ticket", dict(INPUT, units=4), "same")
        list(pool.map(claim, range(4)))
        while runs.advance(tenant, "more"):
            pass
    assert calls == ["prepare", "review"]
    assert len(runs.history(tenant)) == 1
    uid = ids.pop()
    review = runs.get(tenant, uid)
    assert review["status"] == "interrupted"

    def decide(index: int) -> bool:
        barrier.wait()
        try:
            runs.decide(tenant, str(index), uid, review["digest"], True, str(index))
        except RuntimeError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(decide, range(4))) == 1
    assert runs.advance(tenant, "next")
    assert calls == ["prepare", "review", "review"]


def test_committed_step_recovered_without_repeating(
    db: Database, tenant: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    runs = Runs(db, registry(calls))
    job = runs.submit(tenant, "runner", "ticket", INPUT, "request")
    original = WorkflowTimeline.run

    def interrupted(*args: Any, **kwargs: Any) -> Record:
        original(*args, **kwargs)
        raise SystemExit("lost worker")

    with monkeypatch.context() as patch:
        patch.setattr(WorkflowTimeline, "run", interrupted)
        with pytest.raises(SystemExit):
            runs.advance(tenant, "lost")
    assert runs.history(tenant) == [job]
    result = Runs(db, registry(calls)).advance(tenant, "replacement")
    assert result and result["worker"] == "lost" and result["status"] == "running"
    assert calls == ["prepare"]


def test_uncertain_step_never_repeats(db: Database, tenant: str) -> None:
    calls: list[str] = []
    spec = registry(calls)

    def die(model: str) -> Workflow:
        raise SystemExit("lost after reservation")

    spec["ticket"]["factory"] = die
    runs = Runs(db, spec)
    job = runs.submit(tenant, "runner", "ticket", INPUT, "request")
    with pytest.raises(SystemExit):
        runs.advance(tenant, "lost")
    fresh = Runs(db, registry(calls))
    with pytest.raises(RuntimeError, match="held"):
        fresh.advance(tenant, "replacement")
    assert fresh.get(tenant, job["id"])["status"] == "pending"
    assert fresh.advance(tenant, "again") is None
    assert calls == []


def test_budget_and_revision_checked_at_dispatch(
    db: Database, tenant: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    spec = registry(calls)
    monkeypatch.setattr("fleet_runs._TENANT_LIMIT", 30)
    runs = Runs(db, spec)
    job = runs.submit(tenant, "runner", "ticket", INPUT, "request")
    with pytest.raises(RuntimeError, match="limit"):
        runs.submit(tenant, "runner", "ticket", INPUT, "different")
    assert runs.history(tenant) == [job]
    spec["ticket"]["revision"] = "v2"
    with pytest.raises(RuntimeError, match="held"):
        Runs(db, spec).advance(tenant, "worker")
    assert calls == []
    assert runs.advance(tenant, "worker") is None


def test_rerun_cannot_inherit_approval_or_edit_derived_state(
    db: Database, tenant: str
) -> None:
    calls: list[str] = []
    runs = Runs(db, registry(calls))
    uid = runs.submit(tenant, "runner", "ticket", INPUT, "one")["id"]
    assert runs.advance(tenant, "worker")
    assert runs.advance(tenant, "worker")
    runs.decide(tenant, "other", uid, runs.get(tenant, uid)["digest"], True, "two")
    assert runs.advance(tenant, "worker")
    assert runs.advance(tenant, "worker")
    done = runs.get(tenant, uid)
    for i in done["rerunnable"]:
        assert "approved" not in done["frames"][i]["state"]
    child = runs.branch(tenant, "runner", uid, done["digest"], 1, {}, "three")
    assert runs.advance(tenant, "worker")
    rerun = runs.get(tenant, child["id"])
    assert rerun["status"] == "interrupted"
    assert rerun["branchable"] == []
    with pytest.raises(ValueError):
        runs.branch(
            tenant, "runner", child["id"], rerun["digest"], 0, {"units": 9}, "four"
        )


@pytest.mark.parametrize("pause", [False, True])
def test_parallel_step_atomic_at_join(db: Database, tenant: str, pause: bool) -> None:
    spec = registry([])

    def factory(model: str) -> Workflow:
        graph = Workflow("ticket")

        def right(ctx: WorkflowContext) -> Record:
            if pause:
                raise WorkflowPause({"question": "Approve?"})
            return {"right": 2}

        graph.add_node("start", lambda ctx: {}).unwrap()
        graph.add_node("left", lambda ctx: {"left": 1}).unwrap()
        graph.add_node("right", right).unwrap()
        graph.add_node(
            "join", lambda ctx: {"total": ctx.state["left"] + ctx.state["right"]}
        ).unwrap()
        graph.set_entry_point("start").unwrap()
        graph.add_fan_out("start", ["left", "right"], "join").unwrap()
        graph.add_edge("join").unwrap()
        return graph

    spec["ticket"]["factory"] = factory
    runs = Runs(db, spec)
    uid = runs.submit(tenant, "runner", "ticket", INPUT, "one")["id"]
    first = runs.advance(tenant, "worker")
    assert first and first["timestamp_ms"] > 0
    assert runs.history(tenant) == [first]
    frame = runs.get(tenant, uid)["frames"][-1]
    if pause:
        assert first["status"] == "failed"
        assert "left" not in frame["state"]
        assert runs.advance(tenant, "worker") is None
    else:
        assert first["status"] == "running"
        assert frame["state"] == dict(INPUT, left=1, right=2)
        assert Runs(db, spec).advance(tenant, "another")
        assert runs.get(tenant, uid)["frames"][-1]["state"]["total"] == 3


def test_decision_and_job_share_snapshot(
    db: Database, tenant: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import fleet_runs

    queue = Runs(db, registry([]))
    uid = queue.submit(tenant, "runner", "ticket", INPUT, "new")["id"]
    queue.advance(tenant, "one")
    queue.advance(tenant, "two")
    original = fleet_runs._job

    def interleave(cur: Any, tenant: str, uid: str) -> Record:
        job = original(cur, tenant, uid)
        monkeypatch.setattr(fleet_runs, "_job", original)
        queue.decide(tenant, "reviewer", uid, job["digest"], True, "approve")
        return job

    monkeypatch.setattr(fleet_runs, "_job", interleave)
    old = queue.get(tenant, uid)
    assert old["status"] == "interrupted" and old["decision"] is None
    assert queue.get(tenant, uid)["decision"]["approved"]
