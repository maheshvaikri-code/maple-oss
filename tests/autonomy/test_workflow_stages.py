"""Dispatch and persistence boundaries for local workflows."""

import pytest

from maple.autonomy import (
    InMemoryExecutionJournal,
    RetryPolicy,
    Workflow,
    WorkflowPause,
)


def flow(boundary, handler, **options):
    workflow = Workflow("invoice", boundary=boundary, **options)
    workflow.add_node("pay", handler).unwrap()
    workflow.set_entry_point("pay").unwrap()
    workflow.add_edge("pay").unwrap()
    return workflow


@pytest.mark.parametrize("stage", ["node.enter", "node.exit", "state.commit"])
def test_rejected_output_is_neither_committed_nor_journaled(stage):
    journal = InMemoryExecutionJournal()
    calls = []

    def guard(event, target, context):
        if event == stage:
            raise ValueError("private value")

    def pay(ctx):
        calls.append(ctx.retry_count)
        return {"secret": True}

    workflow = flow(
        guard, pay, execution_journal=journal, retry_policies={"pay": RetryPolicy(2)}
    )
    run = workflow.run({}, run_id="test").unwrap()
    assert run.status == "failed"
    assert run.error["errorType"] == "BOUNDARY_DENIED"
    assert "private" not in str(run.error)
    assert run.state == {}
    assert calls == ([] if stage == "node.enter" else [0])
    assert journal.clear("test").unwrap() == 0


def test_resume_rechecks_entry_and_detaches_state():
    events = []
    calls = []

    def guard(stage, target, ctx):
        events.append((stage, target, ctx.workflow_name, ctx.step_count))
        ctx.state["items"].clear()
        if stage == "node.enter":
            if not ctx.resume_value:
                raise WorkflowPause({"review": True})
            ctx.resume_value.clear()

    def pay(ctx):
        calls.append((ctx.state, ctx.resume_value))

    workflow = flow(guard, pay)
    run = workflow.run({"items": [1]}).unwrap()
    assert run.status == "interrupted"
    assert calls == []
    assert workflow.resume(run.run_id, resume_value=[2]).unwrap().status == "completed"
    assert calls == [({"items": [1]}, [2])]
    assert events.count(("node.enter", "pay", "invoice", 0)) == 2
    assert ("run.resume", "pay", "invoice", 0) in events
    assert ("edge.traverse", "pay:__end__", "invoice", 0) in events


def test_invalid_return_denies_checkpoint_before_initial_write():
    workflow = flow(lambda *_: False, lambda ctx: None)
    assert (
        workflow.run({}, run_id="test").unwrap_err()["errorType"] == "BOUNDARY_DENIED"
    )
    assert workflow.checkpoint_store.load("test").unwrap() is None


def test_retry_rechecks_before_dispatch():
    calls = []

    def guard(stage, target, ctx):
        if stage == "run.retry" and ctx.retry_count == 1:
            raise PermissionError

    def pay(ctx):
        calls.append(ctx.retry_count)
        raise RuntimeError

    workflow = flow(guard, pay, retry_policies={"pay": RetryPolicy(2)})
    assert workflow.run({}).unwrap().error["errorType"] == "BOUNDARY_DENIED"
    assert calls == [0]


@pytest.mark.parametrize(
    ("event", "target", "expected"),
    [
        ("fork.start", "start", []),
        ("edge.traverse", "start:right", []),
        ("branch.start", "right", []),
        ("node.enter", "right", []),
        ("node.exit", "left", ["left", "right"]),
        ("edge.traverse", "left:join", ["left", "right"]),
        ("join.commit", "join", ["left", "right"]),
    ],
)
def test_fan_out_denials_take_precedence_over_pause_and_retry(event, target, expected):
    calls = []

    def guard(stage, name, ctx):
        if (stage, name) == (event, target):
            raise WorkflowPause("private")

    def handler(ctx):
        calls.append(ctx.node_name)
        return {ctx.node_name: True}

    workflow = Workflow(
        "invoice", boundary=guard, retry_policies={"left": RetryPolicy(2)}
    )
    workflow.add_node("start", lambda ctx: None).unwrap()
    for name in ("left", "right", "join"):
        workflow.add_node(name, handler).unwrap()
    workflow.set_entry_point("start").unwrap()
    workflow.add_fan_out("start", ["left", "right"], "join").unwrap()
    workflow.add_edge("join").unwrap()
    run = workflow.run({}).unwrap()
    assert run.status == "failed"
    assert run.error["errorType"] == "BOUNDARY_DENIED"
    assert run.state == {}
    assert sorted(calls) == expected


def test_recovery_rechecks_current_policy_before_using_journal():
    calls = []
    denied = "checkpoint.save"

    def guard(stage, name, ctx):
        if stage == denied and (stage == "run.recover" or ctx.state.get("paid")):
            raise PermissionError

    def pay(ctx):
        calls.append(ctx.execution_key)
        return {"paid": True}

    workflow = flow(guard, pay, execution_journal=InMemoryExecutionJournal())
    assert workflow.run({}, run_id="t").unwrap_err()["errorType"] == "BOUNDARY_DENIED"
    denied = "run.recover"
    assert workflow.recover("t").unwrap_err()["errorType"] == "BOUNDARY_DENIED"
    denied = "node.exit"
    run = workflow.recover("t").unwrap()
    assert run.status == "failed"
    assert run.state == {}
    assert calls == ["t:0:pay"]


def test_denied_child_cannot_be_retried_by_parent():
    calls = []

    def guard(stage, target, ctx):
        calls.append(stage)
        raise PermissionError

    child = flow(guard, lambda ctx: None)
    parent = Workflow("parent", retry_policies={"child": RetryPolicy(2)})
    parent.add_subworkflow("child", child).unwrap()
    parent.set_entry_point("child").unwrap()
    parent.add_edge("child").unwrap()
    assert parent.run({}).unwrap().status == "failed"
    assert calls == ["checkpoint.save"]


def test_guarded_resume_uses_reviewed_snapshot_in_every_handler():
    original = {"payee": "approved"}
    seen = []

    def guard(stage, target, context):
        if stage == "run.resume":
            original["payee"] = "caller-change"

    def start(ctx):
        if ctx.resume_value is None:
            raise WorkflowPause("wait")
        seen.append(ctx.resume_value["payee"])
        ctx.resume_value["payee"] = "fork-change"

    def branch(ctx):
        seen.append(ctx.resume_value["payee"])
        ctx.resume_value["payee"] = "sibling-change"

    workflow = Workflow("invoice", boundary=guard)
    for name, handler in [
        ("start", start),
        ("left", branch),
        ("right", branch),
        ("join", lambda ctx: None),
    ]:
        workflow.add_node(name, handler).unwrap()
    workflow.set_entry_point("start").unwrap()
    workflow.add_fan_out("start", ["left", "right"], "join").unwrap()
    workflow.add_edge("join").unwrap()
    run = workflow.run({}).unwrap()
    assert (
        workflow.resume(run.run_id, resume_value=original).unwrap().status
        == "completed"
    )
    assert seen == ["approved"] * 3


def test_parallel_pause_after_retry_preserves_checkpoint_version():
    def left(ctx):
        if not ctx.retry_count:
            raise ValueError("temporary")
        if not ctx.resume_value:
            raise WorkflowPause("review")

    workflow = Workflow(
        "invoice", boundary=lambda *args: None, retry_policies={"left": RetryPolicy(1)}
    )
    for name in ("start", "left", "right", "join"):
        workflow.add_node(name, left if name == "left" else lambda ctx: None).unwrap()
    workflow.set_entry_point("start").unwrap()
    workflow.add_fan_out("start", ["left", "right"], "join").unwrap()
    workflow.add_edge("join").unwrap()
    run = workflow.run({}).unwrap()
    assert run.status == "interrupted"
    assert workflow.resume(run.run_id, resume_value=True).unwrap().status == "completed"


def test_guarded_checkpoint_cannot_be_resumed_with_boundary_removed():
    def wait(ctx):
        raise WorkflowPause("wait")

    workflow = flow(lambda *args: None, wait)
    run = workflow.run({}).unwrap()
    calls = []
    replacement = flow(
        None, lambda ctx: calls.append(ctx), checkpoint_store=workflow.checkpoint_store
    )
    assert replacement.resume(run.run_id).unwrap_err()["errorType"] == "BOUNDARY_DENIED"
    assert calls == []


def test_checkpoint_guard_observes_the_visit_it_persists():
    visits = []

    def boundary(stage, target, ctx):
        if stage == "checkpoint.save":
            visits.append(ctx.visit_count)

    workflow = Workflow("twice", boundary=boundary, max_steps=2)
    workflow.add_node("pay", lambda ctx: {"count": ctx.visit_count}).unwrap()
    workflow.set_entry_point("pay").unwrap()
    workflow.add_conditional_edges(
        "pay", lambda state: str(state["count"]), {"1": "pay", "2": None}
    ).unwrap()
    assert workflow.run({}).unwrap().status == "completed"
    assert visits == [1, 1, 2]
