"""Bounded, offline Studio plans. Only fixed synthetic handlers can run."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, fields
from typing import Any

_PLAN_FIELDS = {
    "name",
    "inputType",
    "outputType",
    "output",
    "trigger",
    "event",
    "interval",
    "steps",
}
_HANDLERS = (
    "identity",
    "uppercase",
    "length",
    "double",
    "agent-triage",
    "flaky",
    "slow",
    "fail",
)
_TYPES = ("integer", "string")
_SLOW_MS = 500
_WORKERS = 4


@dataclass(frozen=True)
class _Step:
    name: str
    handler: str
    source: str
    group: str
    when: str
    retries: int
    timeout: int
    onError: str


_STEP_FIELDS = {field.name for field in fields(_Step)}


def _identifier(value: object) -> bool:
    return (
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", value) is not None
    )


def _between(value: object, lower: int, upper: int) -> bool:
    return type(value) is int and lower <= value <= upper


def _text(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) <= 128
        and value.isascii()
        and value.isprintable()
    )


def _parse_step(raw: object) -> _Step:
    if not isinstance(raw, dict) or raw.keys() != _STEP_FIELDS:
        raise ValueError("Supply exactly the workflow step fields.")
    step = _Step(**raw)
    if not _identifier(step.name) or not _identifier(step.source):
        raise ValueError("Use valid step names and sources.")
    if step.group != "" and not _identifier(step.group):
        raise ValueError("Supply a group identifier or leave the group empty.")
    if step.handler not in _HANDLERS or step.onError not in ("stop", "continue"):
        raise ValueError("Choose a supported handler and error route.")
    if not _text(step.when):
        raise ValueError("Use up to 128 printable ASCII characters for the condition.")
    if not _between(step.retries, 0, 3) or not _between(step.timeout, 1, 5000):
        raise ValueError("Choose 0–3 retries and a timeout of 1–5000 ms.")
    return step


def _result_type(handler: str, source: str) -> str:
    if handler in ("uppercase", "length") and source != "string":
        raise ValueError("Uppercase and length require a string.")
    if handler == "double" and source != "integer":
        raise ValueError("Double requires an integer.")
    return {"length": "integer", "agent-triage": "string"}.get(handler, source)


def _compile(plan: object) -> tuple[str, str, list[list[_Step]]]:
    if not isinstance(plan, dict) or plan.keys() != _PLAN_FIELDS:
        raise ValueError("Supply exactly the workflow plan fields.")
    if not all(_identifier(plan[key]) for key in ("name", "event", "output")):
        raise ValueError("Use valid workflow, event and output identifiers.")
    if plan["trigger"] not in ("manual", "event", "schedule") or not _between(
        plan["interval"], 1, 86400
    ):
        raise ValueError("Choose a trigger and interval of 1–86400 seconds.")
    if plan["inputType"] not in _TYPES or plan["outputType"] not in _TYPES:
        raise ValueError("Choose string or integer input and output types.")
    steps = plan["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
        raise ValueError("Supply 1–64 workflow steps.")

    batches: list[list[_Step]] = []
    groups: set[str] = set()
    types = {"input": plan["inputType"]}
    for raw in steps:
        step = _parse_step(raw)
        if step.name in types:
            raise ValueError("Use unique step names other than input.")
        if not step.group or not batches or step.group != batches[-1][0].group:
            if step.group and step.group in groups:
                raise ValueError("Keep each parallel group consecutive.")
            groups.add(step.group)
            batches.append([])
        if step.source not in types or any(
            peer.name == step.source for peer in batches[-1]
        ):
            raise ValueError("Map the source to input or a step in an earlier batch.")
        types[step.name] = _result_type(step.handler, types[step.source])
        batches[-1].append(step)
    output = plan["output"]
    if output == "input" or types.get(output) != plan["outputType"]:
        raise ValueError("Map the output to a step of the declared output type.")
    return plan["inputType"], output, batches


def validate(plan: object) -> None:
    """Reject malformed plans and impossible mappings before any work starts."""
    _compile(plan)


def _attempt(
    step: _Step, value: str | int, attempt: int
) -> tuple[str, str | int | None]:
    handler = step.handler
    if handler == "slow" and step.timeout < _SLOW_MS:
        return "timeout", None
    if handler == "fail" or (handler == "flaky" and attempt == 1):
        return "failed", None
    if handler == "agent-triage":
        urgent = value >= 100 if isinstance(value, int) else "urgent" in value.lower()
        return "completed", "urgent" if urgent else "routine"
    if handler == "double":
        doubled = value * 2
        if not _between(doubled, -1000000, 1000000):
            return "failed", None
        return "completed", doubled
    if isinstance(value, str):
        if handler == "uppercase":
            return "completed", value.upper()
        if handler == "length":
            return "completed", len(value)
    return "completed", value


def _run_step(step: _Step, value: str | int | None) -> list[dict[str, Any]]:
    row = {"step": step.name, "handler": step.handler, "group": step.group}
    if value is None or (step.when and step.when != str(value)):
        return [dict(row, attempt=0, status="skipped", output=None)]
    trace: list[dict[str, Any]] = []
    for attempt in range(1, step.retries + 2):
        status, output = _attempt(step, value, attempt)
        trace.append(dict(row, attempt=attempt, status=status, output=output))
        if status == "completed":
            break
    return trace


def execute(plan: object, value: object) -> dict[str, Any]:
    """Run independent peers concurrently and merge evidence in declaration order."""
    input_type, output, batches = _compile(plan)
    if input_type == "string" and not _text(value):
        raise ValueError("Supply up to 128 printable ASCII characters.")
    if input_type == "integer" and not _between(value, -1000000, 1000000):
        raise ValueError("Supply an integer from -1000000 to 1000000.")
    results: dict[str, Any] = {"input": value}
    trace: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=_WORKERS) as pool:
        for batch in batches:
            inputs = [results.get(step.source) for step in batch]
            rows = (
                list(pool.map(_run_step, batch, inputs))
                if len(batch) > 1
                else [_run_step(batch[0], inputs[0])]
            )
            stop = False
            for step, attempts in zip(batch, rows):
                trace.extend(attempts)
                last = attempts[-1]
                if last["status"] == "completed":
                    results[step.name] = last["output"]
                elif last["status"] != "skipped" and step.onError == "stop":
                    stop = True
            if stop:
                return {"status": "failed", "output": None, "trace": trace}
    return {
        "status": "completed" if output in results else "failed",
        "output": results.get(output),
        "trace": trace,
    }
