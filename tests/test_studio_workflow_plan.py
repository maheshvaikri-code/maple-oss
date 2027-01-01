"""Offline Studio workflow contract, including the parallel execution boundary."""

from __future__ import annotations

from copy import deepcopy
from threading import Barrier
from typing import Any

import pytest

from tools import _studio_workflow_plan as engine


def step(name: str, handler: str = "identity", **options: object) -> dict[str, Any]:
    return dict(
        {
            "name": name,
            "handler": handler,
            "source": "input",
            "group": "",
            "when": "",
            "retries": 0,
            "timeout": 100,
            "onError": "stop",
        },
        **options,
    )


def plan(*steps: dict[str, Any], **options: object) -> dict[str, Any]:
    return dict(
        {
            "name": "Demo",
            "inputType": "string",
            "outputType": "string",
            "output": "result",
            "trigger": "manual",
            "event": "invoice",
            "interval": 60,
            "steps": list(steps),
        },
        **options,
    )


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        [],
        plan(),
        plan(step("input")),
        plan(step("result"), step("result")),
        plan(step("result"), extra=True),
        plan(step("result", url="file")),
        plan(step("result"), name="é"),
        plan(step("result"), event="a" * 64),
        plan(step("result"), output="input"),
        plan(step("result"), trigger=[]),
        plan(step("result"), interval=True),
        plan(step("result"), interval=86401),
        plan(step("result"), inputType="blob"),
        plan(step("result"), outputType="integer"),
        plan(step("result", "shell")),
        plan(step("result", "double")),
        plan(step("result", "uppercase"), inputType="integer"),
        plan(step("result", retries=-1)),
        plan(step("result", retries=4)),
        plan(step("result", timeout=0)),
        plan(step("result", timeout=5001)),
        plan(step("result", timeout=1.0)),
        plan(step("result", onError=None)),
        plan(step("result", when="\n")),
        plan(step("result", group=[])),
        plan(step("result", source="later"), step("later")),
        plan(step("a", group="p"), step("result", group="p", source="a")),
        plan(step("a", group="p"), step("b"), step("result", group="p")),
        plan(*(step(f"a{i}") for i in range(64)), step("result")),
    ],
)
def test_invalid_plan_rejected_before_execution(bad: object) -> None:
    with pytest.raises(ValueError):
        engine.validate(bad)
    with pytest.raises(ValueError):
        engine.execute(bad, "test")


@pytest.mark.parametrize("value", [False, 2, None, [], {}, "é", "a\t", "a" * 129])
def test_reject_non_printable_or_wrong_input(value: object) -> None:
    with pytest.raises(ValueError):
        engine.execute(plan(step("result")), value)


def test_integer_bounds_and_overflow_route() -> None:
    spec = plan(step("result", "double"), inputType="integer", outputType="integer")
    for value in (True, 1.0, -1000001, 1000001, "1"):
        with pytest.raises(ValueError):
            engine.execute(spec, value)
    for sign in (-1, 1):
        assert engine.execute(spec, sign * 500000)["output"] == sign * 1000000
        result = engine.execute(spec, sign * 1000000)
        assert result["status"] == "failed" and result["output"] is None


def test_parallel_steps_overlap_and_merge_in_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rendezvous = Barrier(2, timeout=5)
    original = engine._run_step

    def synchronized(
        step: engine._Step, value: str | int | None
    ) -> list[dict[str, Any]]:
        if step.group:
            rendezvous.wait()
        return original(step, value)

    monkeypatch.setattr(engine, "_run_step", synchronized)
    spec = plan(
        step("a", "uppercase", group="pair"),
        step("b", "length", group="pair"),
        step("result", "double", source="b", when="3"),
        outputType="integer",
    )
    before = deepcopy(spec)
    result = engine.execute(spec, "abc")
    assert spec == before
    assert result["status"] == "completed" and result["output"] == 6
    assert [row["output"] for row in result["trace"]] == ["ABC", 3, 6]


def test_failure_stops_after_draining_batch() -> None:
    spec = plan(
        step("a", "fail", group="pair"), step("b", group="pair"), step("result")
    )
    result = engine.execute(spec, "abc")
    assert result["status"] == "failed"
    assert [row["status"] for row in result["trace"]] == ["failed", "completed"]


def test_simulated_timeout_retry_skip_and_continue() -> None:
    spec = plan(
        step("a", "slow", timeout=499, retries=1, onError="continue"),
        step("b", source="a"),
        step("c", when="different"),
        step("d", "flaky", retries=3),
        step("result", "slow", timeout=500, source="d"),
    )
    result = engine.execute(spec, "")
    assert result["status"] == "completed" and result["output"] == ""
    assert [(r["status"], r["attempt"]) for r in result["trace"]] == [
        ("timeout", 1),
        ("timeout", 2),
        ("skipped", 0),
        ("skipped", 0),
        ("failed", 1),
        ("completed", 2),
        ("completed", 1),
    ]
    assert engine.execute(spec, "") == result


def test_missing_output_fails_even_with_successful_sibling() -> None:
    result = engine.execute(plan(step("result", when="yes"), step("other")), "no")
    assert result["status"] == "failed" and result["output"] is None


@pytest.mark.parametrize(
    "value, expected",
    [("URGENT case", "urgent"), ("ok", "routine"), (100, "urgent"), (0, "routine")],
)
def test_synthetic_triage(value: int | str, expected: str) -> None:
    spec = plan(
        step("result", "agent-triage"),
        inputType="string" if isinstance(value, str) else "integer",
    )
    assert engine.execute(spec, value)["output"] == expected


def test_maximum_trace_is_bounded() -> None:
    spec = plan(
        *(
            step(f"s{i}", "fail", retries=3, group="Group", onError="continue")
            for i in range(64)
        ),
        output="s0",
    )
    result = engine.execute(spec, "x" * 128)
    assert result["status"] == "failed"
    assert len(result["trace"]) == 64 * 4
