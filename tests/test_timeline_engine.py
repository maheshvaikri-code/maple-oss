# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline workflow continuation, replay isolation and native boundaries."""

from __future__ import annotations

from copy import deepcopy
from operator import add

import pytest

from maple.autonomy.replay import InMemoryExecutionJournal
from maple.autonomy.workflow import (
    Workflow,
    WorkflowCheckpoint,
    WorkflowContext,
    WorkflowPause,
)
from maple.timetravel._engine import execute


def _route(calls: list[str]) -> Workflow:
    graph = Workflow("route")

    def step(ctx: WorkflowContext) -> dict:
        calls.append(ctx.node_name)
        return {"last": ctx.node_name}

    for name in ("choose", "left", "right"):
        graph.add_node(name, step).unwrap()
    graph.set_entry_point("choose").unwrap()
    graph.add_conditional_edges(
        "choose", lambda s: s["way"], {"a": "left", "b": "right"}
    ).unwrap()
    return graph


def test_unsafe_sources_never_invoke_nodes() -> None:
    calls: list[str] = []
    frames = execute(_route(calls), "one", initial={"way": "a"})
    calls.clear()
    for patch in (
        {"status": "failed"},
        {"error": {"errorType": "uncertain"}},
        {"retry_after": 3},
        {"workflow_name": "x"},
        {"next_node": None},
        {"next_node": "foreign"},
        {"version": 0},
        {"pending_effects": ["payment"]},
    ):
        with pytest.raises(ValueError):
            execute(_route(calls), "two", checkpoint={**frames[0], **patch})
    options: dict
    for options in (
        {"as_node": "unknown"},
        {"initial": {}},
        {"resume": True},
        {"answer": "yes"},
        {"changes": {"way": "unknown"}},
    ):
        with pytest.raises(ValueError):
            execute(_route(calls), "two", checkpoint=frames[1], **options)
    with pytest.raises(ValueError):
        execute(_route(calls), "one", checkpoint=frames[0])
    assert not calls


def test_forks_recompute_selected_route_and_isolate_siblings() -> None:
    calls: list[str] = []
    initial = {"way": "a", "tags": ["start"]}
    original = execute(_route(calls), "one", initial=initial)
    assert calls == ["choose", "left"]
    assert [f["version"] for f in original] == [1, 2, 3]
    assert original[0]["state"] == initial
    assert all(WorkflowCheckpoint.from_dict(f).to_dict() == f for f in original)
    before = deepcopy(original)
    calls.clear()
    rerun = execute(_route(calls), "two", checkpoint=original[1])
    fork = execute(
        _route(calls),
        "three",
        checkpoint=original[1],
        changes={"tags": ["more"], "way": "b"},
        reducers={"tags": add},
    )
    from_end = execute(
        _route(calls),
        "four",
        checkpoint=original[-1],
        as_node="choose",
        changes={"way": "b"},
    )
    terminal = execute(_route(calls), "five", checkpoint=original[-1])
    assert calls == ["left", "right", "right"]
    assert len(terminal) == 1 and terminal[0]["run_id"] == "five"
    assert terminal[0]["status"] == "completed"
    assert from_end[-1]["state"]["last"] == "right"
    assert fork[0]["next_node"] == "right"
    assert fork[-1]["state"]["tags"] == ["start", "more"]
    assert fork[-1]["completed_nodes"] == ["choose", "right"]
    fork[0]["state"]["tags"].clear()
    rerun[-1]["state"]["tags"].append("changed")
    assert fork[-1]["state"]["tags"] == ["start", "more"]
    assert rerun[0]["state"]["tags"] == ["start"]
    assert original == before


def _approval(calls: list[str], depth: int) -> Workflow:
    def ask(ctx: WorkflowContext) -> dict:
        calls.append("ask")
        if ctx.resume_value is None:
            raise WorkflowPause({"question": "continue?"})
        return {"answer": ctx.resume_value}

    def prepare(ctx: WorkflowContext) -> dict:
        calls.append("prepare")
        return {"prepared": ctx.run_id}

    graph = Workflow(f"approval{depth}")
    if depth:
        graph.add_subworkflow("child", _approval(calls, depth - 1)).unwrap()
        graph.set_entry_point("child").unwrap()
    else:
        graph.add_node("prepare", prepare).unwrap()
        graph.add_node("ask", ask).unwrap()
        graph.set_entry_point("prepare").unwrap()
        graph.add_edge("prepare", "ask").unwrap()
    return graph


@pytest.mark.parametrize("depth", [0, 1, 2])
def test_reentry_repeats_pause_resume_preserves_child_progress(depth: int) -> None:
    calls: list[str] = []
    paused = execute(_approval(calls, depth), "one", initial={})[-1]
    original = deepcopy(paused)
    assert paused["status"] == "interrupted"
    again = execute(_approval(calls, depth), "two", checkpoint=paused)
    assert again[-1]["status"] == "interrupted"
    assert calls == ["prepare", "ask"] + (["prepare"] if depth else []) + ["ask"]
    calls.clear()
    resumed = execute(
        _approval(calls, depth), "three", checkpoint=paused, resume=True, answer=False
    )
    assert calls == ["ask"]
    assert resumed[-1]["status"] == "completed"
    assert resumed[-1]["state"]["answer"] is False
    assert paused == original
    if depth:
        assert (
            resumed[0]["interrupt_payload"]["run_id"]
            != paused["interrupt_payload"]["run_id"]
        )
        del paused["_child"]
        with pytest.raises(ValueError):
            execute(
                _approval(calls, depth),
                "four",
                checkpoint=paused,
                resume=True,
                answer=True,
            )
        assert calls == ["ask"]


def _parallel() -> Workflow:
    graph = Workflow("parallel")
    graph.add_node("spawn", lambda c: {}).unwrap()
    graph.add_node("first", lambda c: {"a": 1}).unwrap()
    graph.add_node("second", lambda c: {"b": 2}).unwrap()
    graph.add_node("join", lambda c: {"sum": c.state["a"] + c.state["b"]}).unwrap()
    graph.set_entry_point("spawn").unwrap()
    graph.add_fan_out("spawn", ["first", "second"], "join").unwrap()
    return graph


def test_parallel_commit_is_one_forkable_step() -> None:
    frames = execute(_parallel(), "one", initial={})
    assert frames[1]["completed_nodes"] == ["spawn", "first", "second"]
    assert frames[1]["step_count"] == 1
    assert frames[-1]["state"]["sum"] == 3
    child = execute(_parallel(), "two", checkpoint=frames[1], changes={"a": 5})
    assert child[-1]["state"]["sum"] == 7
    for source in ("spawn", "first"):
        with pytest.raises(ValueError):
            execute(_parallel(), "three", checkpoint=frames[1], as_node=source)


def test_limits_failure_and_boundary() -> None:
    calls: list[str] = []
    graph = _route(calls)
    graph.max_steps = 1
    frames = execute(graph, "one", initial={"way": "a"})
    assert frames[-1]["error"]["errorType"] == "MAX_STEPS_REACHED"
    with pytest.raises(ValueError):
        execute(_route(calls), "two", checkpoint=frames[-1])
    tiny = _route(calls)
    tiny.max_state_bytes = 32
    with pytest.raises(ValueError):
        execute(tiny, "three", checkpoint=frames[1], changes={"x": "x" * 32})
    guarded = _route(calls)
    guarded.boundary = lambda stage, node, ctx: (
        stage if stage == "state.commit" else None
    )
    with pytest.raises(ValueError):
        execute(guarded, "four", checkpoint=frames[1], changes={"way": "b"})
    assert calls == ["choose"]


@pytest.mark.parametrize("stage", ["edge.traverse", "state.commit", "checkpoint.save"])
def test_guarded_edits_and_missing_policy_fail_closed(stage: str) -> None:
    calls: list[str] = []

    def guarded() -> Workflow:
        graph = _route(calls)
        graph.boundary = lambda check, node, ctx: (
            check if check == stage and ctx.state["way"] == "b" else None
        )
        return graph

    original = execute(guarded(), "one", initial={"way": "a"})
    calls.clear()
    with pytest.raises(ValueError):
        execute(guarded(), "two", checkpoint=original[1], changes={"way": "b"})
    with pytest.raises(ValueError):
        execute(_route(calls), "three", checkpoint=original[1])
    assert not calls


def test_journal_is_rejected_before_any_handler_runs() -> None:
    calls: list[str] = []
    graph = _route(calls)
    graph.execution_journal = InMemoryExecutionJournal()
    with pytest.raises(ValueError):
        execute(graph, "one", initial={"way": "a"})
    assert not calls


def test_failure_retains_category_without_handler_exception() -> None:
    def broken(ctx: WorkflowContext) -> dict:
        raise RuntimeError("sensitive-model-error")

    graph = Workflow("failed")
    graph.add_node("broken", broken).unwrap()
    graph.set_entry_point("broken").unwrap()
    frames = execute(graph, "one", initial={})
    assert frames[-1]["status"] == "failed"
    assert frames[-1]["error"] == {"errorType": "NODE_EXECUTION_ERROR"}
    assert "sensitive-model-error" not in repr(frames)


def test_history_overflow_does_not_drop_frames() -> None:
    graph = Workflow("repeat")
    graph.add_node("loop", lambda ctx: {}).unwrap()
    graph.set_entry_point("loop").unwrap()
    graph.add_edge("loop", "loop").unwrap()
    with pytest.raises(ValueError, match="history exceeds"):
        execute(graph, "one", initial={"value": "x" * 900_000})


def test_route_survives_a_second_fork_and_rerun() -> None:
    calls: list[str] = []
    root = execute(_route(calls), "one", initial={"way": "a"})
    fork = execute(
        _route(calls),
        "two",
        checkpoint=root[-1],
        changes={"way": "b"},
        as_node="choose",
    )
    rerun = execute(_route(calls), "three", checkpoint=fork[0])
    for uid, seed in (("four", fork[0]), ("five", rerun[0])):
        child = execute(_route(calls), uid, checkpoint=seed, changes={"tags": ["new"]})
        assert child[-1]["state"]["last"] == "right"
    assert calls == ["choose", "left", "right", "right", "right", "right"]
