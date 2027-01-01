from __future__ import annotations

from contextvars import ContextVar
from threading import Event
from typing import cast

import pytest

from maple.agents._compose import (
    conditional,
    critic,
    parallel,
    planner,
    researcher,
    serial,
    supervisor,
    swarm,
)
from maple.core.result import Result


def test_failure_stops_pipeline_and_drains_peers() -> None:
    finished = Event()
    downstream: list[str] = []

    def fail(goal: str) -> Result[str, str]:
        return Result.err("private detail")

    def peer(goal: str) -> str:
        finished.set()
        return goal

    def publish(goal: str) -> str:
        downstream.append(goal)
        return goal

    with pytest.raises(ValueError, match="stage failed") as exc:
        serial(parallel(fail, peer), publish)("target")
    assert "private" not in str(exc.value)
    assert finished.is_set()
    assert not downstream


def test_limits_apply_across_nested_work_before_dispatch() -> None:
    calls: list[str] = []

    def record(goal: str) -> str:
        calls.append(goal)
        return goal

    block = serial(*([record] * 16))
    with pytest.raises(ValueError):
        serial(block, block, record)
    with pytest.raises(ValueError):
        parallel(*([record] * 9))
    with pytest.raises(ValueError):
        serial()
    with pytest.raises(ValueError):
        parallel()
    with pytest.raises(ValueError):
        serial(record)("x" * 65537)
    assert not calls
    assert serial(block, block).run("ok") == "ok"
    assert len(calls) == 32


def test_parallel_overlaps_but_merges_in_declaration_order() -> None:
    second_done = Event()
    tenant = ContextVar("tenant", default="unknown")
    tenant.set("alpha")

    def first(goal: str) -> str:
        assert second_done.wait(timeout=2)
        return tenant.get() + goal

    def second(goal: str) -> str:
        tenant.set("beta")
        second_done.set()
        return tenant.get() + goal

    assert parallel(first, second)("!") == "alpha!\nbeta!"
    assert tenant.get() == "alpha"


def test_conditional_and_supervisor_dispatch_only_selected_stage() -> None:
    routes = {"upper": str.upper, "lower": str.lower}
    route = supervisor(
        lambda goal: "upper" if goal.startswith("A") else "lower", routes
    )
    routes.clear()
    flow = conditional(str.isalpha, route, str.strip)
    assert flow("Ab") == "AB"
    assert flow.run("Ba") == "ba"
    assert flow("  Ba  ") == "Ba"
    with pytest.raises(ValueError):
        supervisor(lambda goal: "missing", {"known": str.upper})("x")


def test_team_patterns_route_intermediate_outputs() -> None:
    def lookup(goal: str) -> Result[str, str]:
        return Result.ok("source " + goal)

    investigate = researcher(lookup, lambda evidence: "cite " + evidence)
    execute = planner(lambda goal: "plan " + goal, lambda plan: "do " + plan)
    review = critic(execute, lambda draft: "review " + draft, str.upper)
    team = swarm(
        investigate,
        review,
        decide=lambda notes: notes.replace("\n", " | "),
    )
    assert team("x") == "cite source x | DO PLAN X | REVIEW DO PLAN X"


def test_oversize_output_and_parallel_merge_rejected() -> None:
    with pytest.raises(ValueError):
        serial(lambda goal: "a" * 65537)("x")
    with pytest.raises(ValueError):
        parallel(str.upper, str.lower)("x" * 32768)


def test_nested_depth_and_workers_are_bounded() -> None:
    nested = serial(str.upper)
    for _ in range(7):
        nested = serial(nested)
    assert nested("x") == "X"
    with pytest.raises(ValueError):
        serial(nested)
    peers = parallel(*([str.upper] * 8))
    assert peers("x") == "\n".join(["X"] * 8)
    with pytest.raises(ValueError):
        parallel(peers)


def test_invalid_routes_and_predicate_rejected() -> None:
    with pytest.raises(ValueError):
        supervisor(str.lower, {})
    with pytest.raises(ValueError):
        supervisor(str.lower, {" ": str.upper})
    with pytest.raises(ValueError):
        conditional(lambda goal: cast(bool, 1), str.upper, str.lower)("x")


def test_callback_exception_propagates_without_retry() -> None:
    calls: list[str] = []

    def fail(goal: str) -> str:
        calls.append(goal)
        raise LookupError("unknown key")

    with pytest.raises(LookupError):
        serial(fail, str.lower)("x")
    assert calls == ["x"]
