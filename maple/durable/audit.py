# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Seal and check independent administrative evidence. See docs/audit.md."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from ._inventory import validate_workspace
from .db import DurableError

__all__ = ["Anchor", "Event", "seal", "verify", "verify_batches", "archive_eligible"]

_MAX_BATCHES = 128
_MAX_EVENTS = 4096
_MAX_BYTES = 2**21
_ID = re.compile("[A-Za-z0-9_-]{1,100}")


@dataclass(frozen=True)
class Event:
    """One independent observation with opaque identifiers and UTC epoch seconds."""

    sequence: int
    observed_at: int
    actor: str
    action: str
    target: str
    outcome: str


@dataclass(frozen=True)
class Anchor:
    """Record separately with the trusted operator at the named cutover."""

    workspace: str
    cutover: str
    first: int
    last: int
    sha256: str


def _number(value: int) -> bool:
    return type(value) is int and 0 < value < 2**63


def _identifier(value: str) -> bool:
    return type(value) is str and _ID.fullmatch(value) is not None


def _header(workspace: str, cutover: str) -> str:
    validate_workspace(workspace)
    if not _identifier(workspace) or not _identifier(cutover):
        raise DurableError("INVALID_AUDIT")
    return f"maple-audit-v1,{workspace},{cutover}"


def _line(event: Event, expected: int) -> str:
    if (
        type(event) is not Event
        or not _number(event.sequence)
        or not _number(event.observed_at)
        or not all(map(_identifier, (event.actor, event.action, event.target)))
        or type(event.outcome) is not str
        or event.outcome not in ("allowed", "denied", "failed")
    ):
        raise DurableError("INVALID_AUDIT")
    if event.sequence != expected:
        raise DurableError("AUDIT_GAP")
    return (
        f"{event.sequence},{event.observed_at},{event.actor},"
        f"{event.action},{event.target},{event.outcome}"
    )


def seal(
    workspace: str, cutover: str, events: tuple[Event, ...]
) -> tuple[bytes, Anchor]:
    """Encode one contiguous observation batch and return its independent pin."""
    if (
        type(events) is not tuple
        or not 1 <= len(events) <= _MAX_EVENTS
        or type(events[0]) is not Event
    ):
        raise DurableError("INVALID_AUDIT")
    lines = [_header(workspace, cutover)]
    first = events[0].sequence
    if not _number(first):
        raise DurableError("INVALID_AUDIT")
    lines.extend(_line(event, first + i) for i, event in enumerate(events))
    data = ("\n".join(lines) + "\n").encode("ascii")
    return data, Anchor(
        workspace, cutover, first, events[-1].sequence, hashlib.sha256(data).hexdigest()
    )


def _parse(line: str) -> Event:
    # Bound decimal conversions even on interpreters without an integer digit limit.
    try:
        seq, at, actor, action, target, outcome = line.split(",", 5)
        if len(seq) > 19 or len(at) > 19:
            raise DurableError("INVALID_AUDIT")
        return Event(int(seq), int(at), actor, action, target, outcome)
    except ValueError:
        raise DurableError("INVALID_AUDIT") from None


def verify(data: bytes, anchor: Anchor) -> tuple[Event, ...]:
    """Return events or raise DurableError for invalid or altered evidence."""
    if (
        type(anchor) is not Anchor
        or not _number(anchor.first)
        or not _number(anchor.last)
        or not 0 <= anchor.last - anchor.first < _MAX_EVENTS
        or type(anchor.sha256) is not str
        or not re.fullmatch("[0-9a-f]{64}", anchor.sha256)
        or type(data) is not bytes
        or len(data) > _MAX_BYTES
        or not data.isascii()
        or not data.endswith(b"\n")
    ):
        raise DurableError("INVALID_AUDIT")
    if data.count(b"\n") != anchor.last - anchor.first + 2:
        raise DurableError("AUDIT_GAP")
    header, *lines = data[:-1].decode("ascii").split("\n")
    if header != _header(anchor.workspace, anchor.cutover):
        raise DurableError("AUDIT_ALTERED")
    events = tuple(map(_parse, lines))
    for offset, event in enumerate(events):
        if _line(event, anchor.first + offset) != lines[offset]:
            raise DurableError("INVALID_AUDIT")
    if hashlib.sha256(data).hexdigest() != anchor.sha256:
        raise DurableError("AUDIT_ALTERED")
    return events


def verify_batches(
    workspace: str,
    cutover: str,
    batches: tuple[tuple[bytes, Anchor], ...],
    *,
    first: int,
    last: int,
) -> None:
    """Require complete ordered coverage of an independently expected interval."""
    _header(workspace, cutover)
    if (
        not _number(first)
        or not _number(last)
        or first > last
        or type(batches) is not tuple
        or len(batches) > _MAX_BATCHES
    ):
        raise DurableError("INVALID_AUDIT")
    expected = first
    for pair in batches:
        if type(pair) is not tuple or len(pair) != 2:
            raise DurableError("INVALID_AUDIT")
        data, anchor = pair
        verify(data, anchor)
        if anchor.workspace != workspace or anchor.cutover != cutover:
            raise DurableError("AUDIT_ALTERED")
        if anchor.first != expected:
            raise DurableError("AUDIT_GAP")
        expected = anchor.last + 1
    if expected != last + 1:
        raise DurableError("AUDIT_GAP")


def archive_eligible(
    data: bytes, anchor: Anchor, *, now: int, retention_seconds: int, held: bool
) -> bool:
    """Check the whole batch against current policy. Never moves or deletes data."""
    if not _number(now) or not _number(retention_seconds) or type(held) is not bool:
        raise DurableError("INVALID_AUDIT_POLICY")
    latest = max(event.observed_at for event in verify(data, anchor))
    return not held and now >= latest + retention_seconds
