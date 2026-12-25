# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""JSON admission state for one immutable policy, serialized by the store.

All operations except validate require a writer transaction. Expirations
count as failures when observed, starting a full cooldown on a trip.
"""

import re
import sys
from typing import Any, Dict, Optional
from uuid import uuid4

from .contract import ConnectError
from .resilience import Limits

__all__ = ["new_state", "validate", "acquire", "valid", "finish", "snapshot"]

_State = Dict[str, Any]
_COUNTERS = (
    "generation",
    "streak",
    "successes",
    "failures",
    "expired",
    "busy",
    "rate_limited",
    "circuit_open",
)
_TICKET = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
)


def new_state() -> _State:
    """Return a fresh state, bound to its limits on first admission or snapshot."""
    return {
        **dict.fromkeys(_COUNTERS, 0),
        "policy": None,
        "last": None,
        "starts": [],
        "active": {},
        "probe": None,
        "opened": None,
    }


def _seconds(value: Any) -> bool:
    return type(value) in (int, float) and 0 <= value <= sys.float_info.max


def _require(condition: bool) -> None:
    if not condition:
        raise ConnectError("control_unavailable")


def validate(state: _State, limits: Limits) -> None:
    """Reject malformed documents or mismatched policy without mutation."""
    if type(limits) is not Limits or limits.calls > 4096 or limits.concurrency > 256:
        raise ConnectError("invalid")
    _validate(state)
    _require(state["policy"] is None or state["policy"] == vars(limits))


def _validate(state: _State) -> None:
    _require(type(state) is dict and state.keys() == new_state().keys())
    for name in _COUNTERS:
        _require(type(state[name]) is int and state[name] >= 0)
    last, policy = state["last"], state["policy"]
    if last is None:
        _require(state == new_state())
        return
    _require(_seconds(last) and type(policy) is dict)
    _require(policy.keys() == vars(Limits()).keys())
    try:
        limits = Limits(**policy)
    except ConnectError:
        raise ConnectError("control_unavailable") from None
    _require(limits.calls <= 4096 and limits.concurrency <= 256)
    starts, active = state["starts"], state["active"]
    _require(type(starts) is list and len(starts) <= limits.calls)
    previous = 0
    for start in starts:
        _require(_seconds(start) and previous <= start <= last)
        previous = start
    _require(type(active) is dict and len(active) <= limits.concurrency)
    for ticket, record in active.items():
        _require(type(ticket) is str and _TICKET.fullmatch(ticket) is not None)
        _require(type(record) is list and len(record) == 2)
        end, generation = record
        _require(_seconds(end) and end > last)
        _require(type(generation) is int and 0 <= generation <= state["generation"])
    opened, probe = state["opened"], state["probe"]
    _require(state["expired"] <= state["failures"])
    _require(state["streak"] <= state["failures"])
    _require((opened is None) == (state["streak"] < limits.failures))
    if opened is None:
        _require(probe is None)
    else:
        _require(_seconds(opened) and opened <= last)
        _require(probe is None or (type(probe) is str and probe in active))
        for ticket, record in active.items():
            _require((ticket == probe) == (record[1] == state["generation"]))


def _settle(state: _State, ticket: str, outcome: str, now: float) -> None:
    _, generation = state["active"].pop(ticket)
    if ticket == state["probe"]:
        state["probe"] = None
    if outcome == "cancelled":
        return
    success = outcome == "success"
    state["successes" if success else "failures"] += 1
    # Pre-trip completions still contribute to lifetime counters.
    if generation != state["generation"]:
        return
    if success:
        state.update(streak=0, opened=None)
    else:
        state["streak"] += 1
        if state["streak"] >= state["policy"]["failures"]:
            state["generation"] += 1
            state["opened"] = now


def _advance(state: _State, now: float, limits: Optional[Limits] = None) -> None:
    if limits is None:
        _validate(state)
    else:
        validate(state, limits)
    _require(_seconds(now) and (state["last"] is None or now >= state["last"]))
    if state["policy"] is None:
        if limits is None:
            return
        state["policy"] = vars(limits).copy()
    state["last"] = now
    expired = [key for key, (end, _) in state["active"].items() if end <= now]
    state["expired"] += len(expired)
    for key in expired:
        _settle(state, key, "failed", now)
    starts = state["starts"]
    window = state["policy"]["window"]
    if starts and now - starts[0] >= window:
        state["starts"] = [start for start in starts if now - start < window]


def _cooldown(state: _State, limits: Limits, now: float) -> float:
    opened = state["opened"]
    return 0 if opened is None else max(0.0, limits.cooldown - (now - opened))


def acquire(state: _State, limits: Limits, now: float, lease: float) -> str:
    """Reserve a UUID ticket or return a counted rejection code."""
    _require(_seconds(now))
    if not _seconds(lease) or not now < now + lease <= sys.float_info.max:
        raise ConnectError("invalid")
    _advance(state, now, limits)
    if state["probe"] is not None or _cooldown(state, limits, now):
        code = "circuit_open"
    elif len(state["active"]) >= limits.concurrency:
        code = "busy"
    elif len(state["starts"]) >= limits.calls:
        code = "rate_limited"
    else:
        ticket = str(uuid4())
        state["starts"].append(now)
        state["active"][ticket] = [now + lease, state["generation"]]
        if state["opened"] is not None:
            state["probe"] = ticket
        return ticket
    state[code] += 1
    return code


def valid(state: _State, ticket: str, now: float) -> bool:
    """Reap expired leases and check membership without extending a lease."""
    _advance(state, now)
    return type(ticket) is str and ticket in state["active"]


def finish(state: _State, ticket: str, outcome: str, now: float) -> bool:
    """Settle once. Cancellation preserves the admission's rate charge."""
    if type(outcome) is not str or outcome not in ("success", "failed", "cancelled"):
        raise ConnectError("invalid")
    if not valid(state, ticket, now):
        return False
    _settle(state, ticket, outcome, now)
    return True


def snapshot(state: _State, limits: Limits, now: float) -> Dict[str, object]:
    """Report Phase 7 health and expired leases after reaping."""
    _advance(state, now, limits)
    cooldown = _cooldown(state, limits, now)
    status = "closed"
    condition = "healthy" if state["successes"] else "unknown"
    if state["streak"]:
        condition = "degraded"
    if state["opened"] is not None:
        status = "open" if cooldown else "half_open"
        condition = "unavailable" if cooldown else "recovering"
    starts = state["starts"]
    wait = limits.window - (now - starts[0]) if len(starts) == limits.calls else 0
    return {
        "state": status,
        "condition": condition,
        "consecutive_failures": state["streak"],
        "in_flight": len(state["active"]),
        "retry_after": max(cooldown, wait),
        **{key: state[key] for key in _COUNTERS if key not in ("generation", "streak")},
    }
