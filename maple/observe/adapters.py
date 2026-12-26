# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in metadata projections from Core. Supply trusted pseudonymous IDs only.

>>> result = EvalResult("fixture", True, 1.0)
>>> eval_event(result, tenant="org", producer="worker", event_id="e",
...            trace_id="run", timestamp_ms=1, agent="a").score_bp
10000
"""

from __future__ import annotations

from hashlib import sha256
from threading import Lock
from typing import Any, Mapping, Optional, Sequence, Tuple

from maple.autonomy.evaluation import EvalResult
from maple.autonomy.events import AgentEvent
from maple.autonomy.workflow import WorkflowRun

from .contract import Event, RateCard, _identifier, _integer, usage
from .ledger import Ledger

__all__ = ["AgentObserver", "eval_event", "workflow_event"]

_TERMINAL = {"run.completed": "ok", "run.failed": "error", "run.cancelled": "cancelled"}


def workflow_event(
    run: WorkflowRun,
    *,
    tenant: str,
    producer: str,
    event_id: str,
    trace_id: str,
    timestamp_ms: int,
    agent: str,
    expected_nodes: Sequence[str],
    expected_status: str = "completed",
    duration_ms: Optional[int] = None,
    expected_state: Optional[Mapping[str, Any]] = None,
    max_retries: Optional[int] = None,
) -> Event:
    """Score ordered nodes, terminal status, optional state subset and retry cap.

    Only counters still present on the snapshot are available. Status reports
    execution outcome even when failure was the expected result. Invalid input
    raises ValueError. Use a pseudonymous workflow name.
    """
    if (
        not isinstance(run, WorkflowRun)
        or expected_status not in ("completed", "failed")
        or run.status not in ("completed", "failed")
    ):
        raise ValueError("expected terminal workflow")
    if (
        not isinstance(expected_nodes, Sequence)
        or isinstance(expected_nodes, (str, bytes))
        or not isinstance(run.completed_nodes, list)
    ):
        raise ValueError("expected ordered workflow nodes")
    for nodes in (expected_nodes, run.completed_nodes):
        if any(type(node) is not str or not node for node in nodes):
            raise ValueError("invalid workflow node")
    _identifier(run.workflow_name)
    retries = 0
    for counts in (run.retry_counts, run.branch_retry_counts):
        if not isinstance(counts, dict):
            raise ValueError("invalid retry counts")
        for count in counts.values():
            _integer(count)
            retries += count
    passed = run.status == expected_status and run.completed_nodes == list(
        expected_nodes
    )
    if max_retries is not None:
        _integer(max_retries)
        passed = passed and retries <= max_retries
    if expected_state is not None:
        if not isinstance(expected_state, Mapping) or not isinstance(run.state, dict):
            raise ValueError("expected workflow state mapping")
        passed = passed and all(
            key in run.state
            and type(run.state[key]) is type(value)
            and run.state[key] == value
            for key, value in expected_state.items()
        )
    return Event(
        tenant,
        producer,
        event_id,
        trace_id,
        timestamp_ms,
        "workflow",
        "ok" if run.status == "completed" else "error",
        agent,
        duration_ms,
        workflow=run.workflow_name,
        retries=retries,
        score_bp=10000 if passed else 0,
    )


def eval_event(
    result: EvalResult,
    *,
    tenant: str,
    producer: str,
    event_id: str,
    trace_id: str,
    timestamp_ms: int,
    agent: str,
    kind: str = "eval",
    model: str = "",
) -> Event:
    """Keep pass/fail, normalized score and rounded ms for eval or retrieval.

    Invalid scores outside [0,1], timings or metadata raise ValueError.
    """
    if (
        not isinstance(result, EvalResult)
        or type(result.passed) is not bool
        or kind not in ("eval", "retrieval")
    ):
        raise ValueError("invalid evaluation")
    if type(result.score) not in (int, float) or not 0 <= result.score <= 1:
        raise ValueError("invalid evaluation score")
    if (
        type(result.duration_ms) not in (int, float)
        or not 0 <= result.duration_ms < 2**63
    ):
        raise ValueError("invalid evaluation duration")
    return Event(
        tenant,
        producer,
        event_id,
        trace_id,
        timestamp_ms,
        kind,
        "ok" if result.passed else "error",
        agent,
        round(result.duration_ms),
        model=model,
        score_bp=round(result.score * 10000),
    )


def _usage_event(event: Event, counts: Any, rates: Optional[RateCard]) -> Event:
    if not isinstance(counts, Mapping):
        raise ValueError("expected usage mapping")
    for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
        if field in counts:
            _integer(counts[field])
    prompt = counts.get("prompt_tokens")
    completion = counts.get("completion_tokens")
    if not prompt or not completion:
        return event
    if counts.get("total_tokens", prompt + completion) != prompt + completion:
        raise ValueError("inconsistent terminal usage")
    return usage(event, prompt, completion, rates=rates)


class AgentObserver:
    """Subscribe via stream.subscribe(observer).unwrap() to one trusted source.

    Run IDs must be unique per producer and agent. Run IDs (used as trace
    IDs) and agent IDs must be pseudonymous. Tool names are hashed for grouping.
    Tool and agent scores indicate execution success only. Terminal replays
    deduplicate by run, tool replays by run and original stream sequence.

    Core reports cumulative totals, with zero also used for unavailable data.
    Missing or zero counts leave usage unknown. Only apply rates to single-model
    runs with complete telemetry and no differential cache/reasoning pricing.
    Partial provider reporting can undercount even when both totals are positive.
    Check failures before trusting reports. This synchronous thread-safe callback
    increments failures and re-raises on invalid events or ledger failures.
    EventStream isolates these exceptions from the running agent.
    """

    def __init__(
        self,
        ledger: Ledger,
        producer: str,
        *,
        model: str,
        rates: Optional[RateCard] = None,
    ) -> None:
        _identifier(producer)
        _identifier(model)
        if rates is not None and type(rates) is not RateCard:
            raise ValueError("invalid rate card")
        self._ledger = ledger
        self._producer = producer
        self._model = model
        self._rates = rates
        self._lock = Lock()
        self._failures = 0

    @property
    def failures(self) -> int:
        """Number of rejected callback deliveries since construction."""
        with self._lock:
            return self._failures

    def __call__(self, event: AgentEvent) -> None:
        try:
            rows = self._project(event)
            if rows:
                self._ledger.append(rows)
        except ValueError:
            with self._lock:
                self._failures += 1
            raise

    def _project(self, event: AgentEvent) -> Tuple[Event, ...]:
        if not isinstance(event, AgentEvent) or type(event.event_type) is not str:
            raise ValueError("expected Core event")
        if event.event_type not in _TERMINAL and event.event_type != "tool.completed":
            return ()
        data = event.payload
        trace = event.run_id
        if (
            not isinstance(data, Mapping)
            or trace is None
            or type(event.timestamp) not in (int, float)
            or not 0 <= event.timestamp < 253402300800
        ):
            raise ValueError("invalid Core metadata")
        agent = data.get("agent_id", "")
        _identifier(agent)
        _identifier(trace)
        key = sha256(f"{agent}/{trace}".encode()).hexdigest()
        parent = "run." + key
        timestamp = int(event.timestamp * 1000)
        tenant = self._ledger.tenant
        if event.event_type == "tool.completed":
            _integer(event.sequence)
            tool = data.get("tool")
            failed = data.get("is_error")
            if (
                type(tool) is not str
                or not 0 < len(tool) <= 1024
                or type(failed) is not bool
            ):
                raise ValueError("invalid tool metadata")
            return (
                Event(
                    tenant,
                    self._producer,
                    f"tool.{key}.{event.sequence}",
                    trace,
                    timestamp,
                    "tool",
                    "error" if failed else "ok",
                    agent,
                    tool=sha256(tool.encode()).hexdigest(),
                    parent_id=parent,
                    score_bp=0 if failed else 10000,
                ),
            )
        status = _TERMINAL[event.event_type]
        run = Event(
            tenant,
            self._producer,
            parent,
            trace,
            timestamp,
            "agent",
            status,
            agent,
            score_bp=10000 if status == "ok" else 0,
        )
        model = Event(
            tenant,
            self._producer,
            "model." + key,
            trace,
            timestamp,
            "model",
            status,
            agent,
            model=self._model,
            parent_id=parent,
        )
        return run, _usage_event(model, data.get("usage", {}), self._rates)
