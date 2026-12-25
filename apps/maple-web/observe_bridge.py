"""Project a Phase 7 browser download onto Core Observe metadata."""

import json
import re
from typing import Any

from maple.observe import Event

_UUID = re.compile(
    r"[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}"
)
_MAX_TRACES = 50
_MAX_SAFE_INTEGER = 2**53 - 1
_COUNTS = {"total", "failures", "cancelled", "evaluated", "mismatches"}
_SCORES = {"pass": 10000, "mismatch": 0, "unscored": None}
_OUTCOMES = {"failed": "error", "timeout": "error", "cancelled": "cancelled"}


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate web report field")
    return result


def _fields(value: object, expected: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict) or value.keys() != expected:
        raise ValueError("invalid web report fields")
    return value


def _duration(ms: object) -> int:
    if (
        isinstance(ms, bool)
        or not isinstance(ms, (float, int))
        or not 0 <= ms <= _MAX_SAFE_INTEGER
    ):
        raise ValueError("invalid web duration")
    # Match Math.round without losing precision at MAX_SAFE_INTEGER.
    whole = int(ms)
    return whole + int(ms - whole >= 0.5)


def _metrics(value: object) -> None:
    # Rollups are untrusted. Core will aggregate the events themselves.
    metrics = _fields(value, _COUNTS | {"p50Ms", "p95Ms"})
    for key in _COUNTS:
        count = metrics[key]
        if type(count) is not int or not 0 <= count <= _MAX_TRACES:
            raise ValueError("invalid web metric count")
    for key in ("p50Ms", "p95Ms"):
        if metrics[key] is not None:
            _duration(metrics[key])


def _assessment(workflow: str, status: str, grade: str, spans: list) -> str:
    """Mirror src/history.ts projection and return the Core workflow status."""
    if status in _OUTCOMES:
        if grade != "unscored" or spans:
            raise ValueError("unexpected assessment for unfinished workflow")
        return _OUTCOMES[status]

    if workflow == "classification":
        if status not in ("ok", "review") or grade != "unscored" or len(spans) != 1:
            raise ValueError("invalid classification assessment")
        span = _fields(spans[0], {"agent", "grade", "durationMs"})
        if (
            span["agent"] not in ("webgpu", "wasm")
            or span["grade"] != grade
            or span["durationMs"] is not None
        ):
            raise ValueError("invalid classification span")
        return "miss" if status == "review" else "ok"

    comparison = workflow == "comparison"
    roles = ("cost", "delivery", "policy") if comparison else ("sum", "bounds")
    if status != "ok" and not (comparison and status == "miss"):
        raise ValueError("invalid evaluated workflow status")
    if grade not in ("pass", "mismatch") or len(spans) != len(roles):
        raise ValueError("invalid workflow assessment")
    for agent, raw in zip(roles, spans):
        span = _fields(raw, {"agent", "grade", "durationMs"})
        if span["agent"] != agent or span["grade"] not in ("pass", "mismatch"):
            raise ValueError("invalid evaluated span")
        if (span["durationMs"] is None) == comparison:
            raise ValueError("unexpected span timing coverage")
    # Winner selection is evaluated separately from the comparison workers.
    mismatch = any(span["grade"] == "mismatch" for span in spans)
    if (mismatch and grade == "pass") or (
        not mismatch and not comparison and grade == "mismatch"
    ):
        raise ValueError("inconsistent web assessment")
    return status


def web_events(data: bytes, tenant: str, producer: str) -> list[Event]:
    """Convert 1..50 unique browser traces. Invalid downloads raise ValueError."""
    if type(data) is not bytes or len(data) > 65536:
        raise ValueError("expected at most 64 KiB of web report data")
    # Each trace has one span array and at most three span objects.
    if data.count(b"[") > 1 + _MAX_TRACES or data.count(b"{") > 2 + 4 * _MAX_TRACES:
        raise ValueError("invalid web report structure")
    try:
        raw = json.loads(data.decode(), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid web report JSON") from None
    report = _fields(raw, {"version", "producer", "metrics", "traces"})
    if (
        type(report["version"]) is not int
        or report["version"] != 1
        or report["producer"] != "maple-web"
    ):
        raise ValueError("unsupported web report")
    _metrics(report["metrics"])
    traces = report["traces"]
    if not isinstance(traces, list) or not 1 <= len(traces) <= _MAX_TRACES:
        raise ValueError("expected 1..50 web traces")

    seen: set[str] = set()
    events = []
    for row in traces:
        trace = _fields(
            row,
            {"id", "workflow", "status", "startedMs", "durationMs", "grade", "spans"},
        )
        uid, workflow, status = trace["id"], trace["workflow"], trace["status"]
        if not isinstance(uid, str) or not _UUID.fullmatch(uid) or uid in seen:
            raise ValueError("invalid or duplicate web trace ID")
        seen.add(uid)
        if workflow not in ("comparison", "summary", "classification"):
            raise ValueError("invalid web workflow")
        spans, grade = trace["spans"], trace["grade"]
        if not isinstance(spans, list) or not isinstance(status, str):
            raise ValueError("invalid web trace")
        outcome = _assessment(workflow, status, grade, spans)
        parent = uid + ":workflow"
        events.append(
            Event(
                tenant,
                producer,
                parent,
                uid,
                trace["startedMs"],
                "workflow",
                outcome,
                "maple-web",
                _duration(trace["durationMs"]),
                workflow,
                score_bp=_SCORES[grade],
            )
        )
        for span in spans:
            agent, ms = span["agent"], span["durationMs"]
            events.append(
                Event(
                    tenant,
                    producer,
                    uid + ":" + agent,
                    uid,
                    trace["startedMs"],
                    "agent",
                    "miss" if status == "review" else "ok",
                    agent,
                    None if ms is None else _duration(ms),
                    workflow,
                    parent_id=parent,
                    score_bp=_SCORES[span["grade"]],
                )
            )
    return events
