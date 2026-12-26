# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Observe v1 metadata. Callers must supply pseudonymous IDs, never user content.

>>> event = Event("org", "svc", "e", "trace", 0, "model", "ok", "a", model="m")
>>> priced = usage(event, 3, 1, cached_tokens=1, rates=RateCard("v1", 5, 8, 1, 9))
>>> Event.from_dict(priced.to_dict()).cost_nusd
19
"""

from __future__ import annotations

import re
from dataclasses import MISSING, dataclass, fields, replace
from typing import Any, Dict, Mapping, Optional

__all__ = ["Event", "RateCard", "usage"]

_END_MS = 253402300800000
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}")
_KINDS = (
    "agent",
    "workflow",
    "model",
    "tool",
    "retrieval",
    "eval",
    "bot",
    "security",
    "handoff",
)
_STATUSES = ("ok", "error", "denied", "cancelled", "miss")


def _identifier(value: str, *, optional: bool = False) -> None:
    if type(value) is not str or not (_ID.fullmatch(value) or (optional and not value)):
        raise ValueError("invalid Observe identifier")


def _integer(value: int, maximum: int = 2**63 - 1) -> None:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("expected bounded nonnegative integer")


@dataclass(frozen=True)
class RateCard:
    """A versioned price per token in nanoUSD. Invalid IDs or rates raise ValueError."""

    rate_id: str
    input_rate: int
    output_rate: int
    cached_rate: int
    reasoning_rate: int

    def __post_init__(self) -> None:
        _identifier(self.rate_id)
        for rate in (
            self.input_rate,
            self.output_rate,
            self.cached_rate,
            self.reasoning_rate,
        ):
            _integer(rate)


@dataclass(frozen=True)
class Event:
    """One observation. Invalid metadata raises ValueError before storage.

    Use UTC Unix milliseconds, basis points for scores and nonnegative signed
    64-bit counts. A model event may omit usage or pricing independently.
    """

    tenant: str
    producer: str
    event_id: str
    trace_id: str
    timestamp_ms: int
    kind: str
    status: str
    agent: str
    duration_ms: Optional[int] = None
    workflow: str = ""
    model: str = ""
    tool: str = ""
    parent_id: str = ""
    retries: int = 0
    score_bp: Optional[int] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    rate_id: str = ""
    input_rate: int = 0
    output_rate: int = 0
    cached_rate: int = 0
    reasoning_rate: int = 0
    version: int = 1

    def __post_init__(self) -> None:
        if type(self.version) is not int or self.version != 1:
            raise ValueError("unsupported Observe version")
        if type(self.kind) is not str or self.kind not in _KINDS:
            raise ValueError("invalid event kind")
        if type(self.status) is not str or self.status not in _STATUSES:
            raise ValueError("invalid event status")
        for value in (
            self.tenant,
            self.producer,
            self.event_id,
            self.trace_id,
            self.agent,
        ):
            _identifier(value)
        for value in (self.workflow, self.tool, self.parent_id, self.rate_id):
            _identifier(value, optional=True)
        _identifier(self.model, optional=self.kind != "model")
        _integer(self.timestamp_ms, _END_MS - 1)
        _integer(self.retries)
        if self.duration_ms is not None:
            _integer(self.duration_ms)
        if self.score_bp is not None:
            _integer(self.score_bp, 10000)
        self._validate_usage()

    def _validate_usage(self) -> None:
        rates = (
            self.input_rate,
            self.output_rate,
            self.cached_rate,
            self.reasoning_rate,
        )
        for rate in rates:
            _integer(rate)
        if not self.rate_id and any(rates):
            raise ValueError("pricing requires a rate ID")
        prompt, completion = self.prompt_tokens, self.completion_tokens
        if self.kind != "model" and (self.rate_id or prompt is not None):
            raise ValueError("only model events support usage and pricing")
        if (prompt is None) != (completion is None):
            raise ValueError("prompt and completion counts must be supplied together")
        if prompt is not None and completion is not None:
            _integer(prompt)
            _integer(completion)
        _integer(self.cached_tokens, prompt or 0)
        _integer(self.reasoning_tokens, completion or 0)

    @property
    def cost_nusd(self) -> Optional[int]:
        """Exact charge, or None if pricing or usage was not observed."""
        if (
            not self.rate_id
            or self.prompt_tokens is None
            or self.completion_tokens is None
        ):
            return None
        return (
            (self.prompt_tokens - self.cached_tokens) * self.input_rate
            + (self.completion_tokens - self.reasoning_tokens) * self.output_rate
            + self.cached_tokens * self.cached_rate
            + self.reasoning_tokens * self.reasoning_rate
        )

    def to_dict(self) -> Dict[str, Any]:
        """Return a detached v1 mapping, including nulls and defaults."""
        return {field.name: getattr(self, field.name) for field in fields(self)}

    @classmethod
    def from_dict(cls, mapping: Mapping[str, Any]) -> Event:
        """Parse v1 metadata. Unknown or missing required keys raise ValueError."""
        if not isinstance(mapping, Mapping) or len(mapping) > len(_FIELDS):
            raise ValueError("invalid event mapping")
        if any(type(key) is not str or key not in _FIELDS for key in mapping):
            raise ValueError("unknown event field")
        if not _REQUIRED.issubset(mapping):
            raise ValueError("missing required event field")
        if mapping.get("rate_id") and not _PRICING.issubset(mapping):
            raise ValueError("incomplete pricing")
        return cls(**mapping)


_FIELDS = frozenset(field.name for field in fields(Event))
_REQUIRED = {"version"} | {
    field.name for field in fields(Event) if field.default is MISSING
}
_PRICING = frozenset(field.name for field in fields(RateCard))


def usage(
    event: Event,
    prompt_tokens: int,
    completion_tokens: int,
    *,
    cached_tokens: int = 0,
    reasoning_tokens: int = 0,
    rates: Optional[RateCard] = None,
) -> Event:
    """Return a model event with usage replaced, retaining prices unless supplied.

    Cached tokens are included in prompt tokens, reasoning in completion.
    Raises ValueError for invalid usage, event or rate card.
    """
    if type(event) is not Event or (rates is not None and type(rates) is not RateCard):
        raise ValueError("expected Observe event and optional rate card")
    _integer(prompt_tokens)
    _integer(completion_tokens)
    return replace(
        event,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cached_tokens=cached_tokens,
        reasoning_tokens=reasoning_tokens,
        **({key: getattr(rates, key) for key in _PRICING} if rates is not None else {}),
    )
