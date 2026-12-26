# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Content-free policy evaluations, guarded transitions and model charges."""

from __future__ import annotations

import re
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from threading import Lock
from typing import Any, Dict
from uuid import uuid4

from maple.autonomy._stage_policy import _STAGES

from .analytics import summarize
from .contract import Event, RateCard, _identifier, _integer, usage
from .ledger import Ledger

__all__ = ["GuardTrace"]

_DURABLE = "guard.durable"
_ACTIONS = frozenset(
    "submit claim approve dispatch consume ready completed awaiting_approval "
    "failed needs_reconciliation uncertain sweep resolve".split()
)
_ERRORS = {"failed", "needs_reconciliation", "uncertain", "sweep"}
_REASONS = {
    "allow": {"clear"},
    "require_approval": {"review"},
    "deny": {"deadline", "scope", "invalid_context", "blocked"},
}
_DECISIONS = {
    f"guard.{stage}.{effect}.{reason}": effect
    for stage in _STAGES
    for effect, reasons in _REASONS.items()
    for reason in reasons
}
_RECORDED = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})"
    r"(?:\.([0-9]{1,6}))?([+-][0-9]{2}:[0-5][0-9]|Z)"
)


def _timestamp(value: object) -> int:
    """Decode PostgreSQL JSON timestamptz without float rounding or local time."""
    match = _RECORDED.fullmatch(value) if type(value) is str else None
    if match:
        stamp, fraction, offset = match.groups("")
        try:
            parsed = datetime.fromisoformat(
                stamp + "." + fraction.ljust(6, "0") + offset.replace("Z", "+00:00")
            )
            return (parsed - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(
                milliseconds=1
            )
        except ValueError:
            pass
    raise ValueError("invalid transition timestamp")


class GuardTrace:
    """Bind one trusted host's opaque worker IDs to one tenant ledger and run.

    Use a distinct trace_id per run. Reserve producer guard.durable for shared
    transitions. Invalid metadata, replay conflicts and ledger errors raise
    ValueError. Calls are synchronous and thread-safe. Evaluations do not
    prove dispatch. Inspect failures on each sink before trusting reports.
    """

    def __init__(
        self, ledger: Ledger, *, producer: str, trace_id: str, agent: str
    ) -> None:
        for value in (producer, trace_id, agent):
            _identifier(value)
        if not isinstance(ledger, Ledger) or producer == _DURABLE:
            raise ValueError("invalid guard trace binding")
        self._ledger = ledger
        self._producer = producer
        self._trace_id = trace_id
        self._agent = agent
        self._lock = Lock()
        self._failures = 0

    @property
    def failures(self) -> int:
        """Evaluation callback validation or storage failures on this instance."""
        with self._lock:
            return self._failures

    def __call__(self, stage: str, effect: str, reason: str) -> None:
        """Record each bound policy evaluation as a distinct security event."""
        try:
            self._ledger.append([self._decision(stage, effect, reason)])
        except ValueError:
            with self._lock:
                self._failures += 1
            raise

    def _decision(self, stage: str, effect: str, reason: str) -> Event:
        if (
            type(stage) is not str
            or stage not in _STAGES
            or type(effect) is not str
            or effect not in _REASONS
            or type(reason) is not str
            or reason not in _REASONS[effect]
        ):
            raise ValueError("invalid guard evaluation")
        return Event(
            self._ledger.tenant,
            self._producer,
            "guard." + uuid4().hex,
            self._trace_id,
            time.time_ns() // 1_000_000,
            "security",
            "ok" if effect == "allow" else "denied",
            self._agent,
            workflow=f"guard.{stage}.{effect}.{reason}",
        )

    def durable(self, status: Dict[str, Any]) -> int:
        """Append the retained portion of a GuardedPlan.status window atomically.

        Poll before the latest 256 transitions roll off. Older events below
        the ledger retention floor are ignored. Returns new rows.
        The shared producer and trace-scoped sequence digest
        make overlapping polls idempotent across hosts, independent of actor.
        """
        rows = status.get("events") if type(status) is dict else None
        if type(rows) is not list or len(rows) > 256:
            raise ValueError("invalid transition window")
        floor = self._ledger.floor_ms
        batch = []
        previous = 0
        for row in rows:
            if type(row) is not dict:
                raise ValueError("invalid transition")
            seq, action = row.get("seq", -1), row.get("event")
            _integer(seq)
            _integer(row.get("generation", -1))
            if seq <= previous or type(action) is not str or action not in _ACTIONS:
                raise ValueError("invalid transition metadata")
            previous = seq
            event_id = sha256(f"{self._trace_id}/{seq}".encode("ascii")).hexdigest()
            event = Event(
                self._ledger.tenant,
                _DURABLE,
                event_id,
                self._trace_id,
                _timestamp(row.get("recorded")),
                "workflow",
                "error" if action in _ERRORS else "ok",
                _DURABLE,
                workflow=action,
            )
            if event.timestamp_ms >= floor:
                batch.append(event)
        return self._ledger.append(batch) if batch else 0

    def model(
        self,
        *,
        event_id: str,
        timestamp_ms: int,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        rates: RateCard,
        cached_tokens: int = 0,
        reasoning_tokens: int = 0,
    ) -> int:
        """Append priced usage. Reuse the same producer-scoped ID and UTC ms on replay.

        Returns one for a new charge and zero for an identical replay.
        """
        if type(rates) is not RateCard:
            raise ValueError("expected Observe rate card")
        event = Event(
            self._ledger.tenant,
            self._producer,
            event_id,
            self._trace_id,
            timestamp_ms,
            "model",
            "ok",
            self._agent,
            model=model,
        )
        priced = usage(
            event,
            prompt_tokens,
            completion_tokens,
            cached_tokens=cached_tokens,
            reasoning_tokens=reasoning_tokens,
            rates=rates,
        )
        return self._ledger.append([priced])

    def summary(self) -> Dict[str, Any]:
        """Return retained trace analytics with evaluation and transition counts."""
        rows = [e for e in self._ledger.read() if e.trace_id == self._trace_id]
        report = summarize(rows)
        decisions: Counter[str] = Counter()
        transitions: Counter[str] = Counter()
        for row in rows:
            if (
                row.kind == "workflow"
                and row.producer == _DURABLE
                and row.workflow in _ACTIONS
            ):
                transitions[row.workflow] += 1
            if row.kind == "security" and row.workflow in _DECISIONS:
                decisions[_DECISIONS[row.workflow]] += 1
        return {
            **report,
            "decisions": dict(decisions),
            "transitions": dict(transitions),
        }
