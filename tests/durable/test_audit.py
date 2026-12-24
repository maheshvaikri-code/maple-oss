"""Independent administrative evidence, including archive readback."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from maple.durable.audit import (
    Anchor,
    Event,
    archive_eligible,
    seal,
    verify,
    verify_batches,
)
from maple.durable.db import DurableError

EVENTS = (
    Event(8, 110, "op1", "grant", "role2", "allowed"),
    Event(9, 130, "op2", "revoke", "role2", "denied"),
    Event(10, 120, "op1", "rotate", "key3", "failed"),
)


def test_missing_reordered_and_duplicate_records() -> None:
    data, anchor = seal("lab", "c1", EVENTS)
    header, a, b, c = data.splitlines(keepends=True)
    for damaged in (b + c, a + c, a + b, b + a + c, a + b + b + c, b""):
        with pytest.raises(DurableError, match="AUDIT_GAP"):
            verify(header + damaged, anchor)
    with pytest.raises(DurableError, match="AUDIT_GAP"):
        seal("lab", "c1", EVENTS[::2])


def test_external_pin_detects_alteration_and_rollback() -> None:
    data, anchor = seal("lab", "c1", EVENTS)
    assert anchor == Anchor("lab", "c1", 8, 10, hashlib.sha256(data).hexdigest())
    for changed in (
        data.replace(b"op2", b"op1"),
        seal("lab", "c0", EVENTS)[0],
        seal("other", "c1", EVENTS)[0],
    ):
        with pytest.raises(DurableError, match="AUDIT_ALTERED"):
            verify(changed, anchor)
    with pytest.raises(DurableError, match="AUDIT_GAP"):
        verify(seal("lab", "c1", EVENTS[:2])[0], anchor)
    for bad in (replace(anchor, first=7), replace(anchor, last=11)):
        with pytest.raises(DurableError, match="AUDIT_GAP"):
            verify(data, bad)


def test_reject_even_pinned_malformed_data() -> None:
    data, anchor = seal("lab", "c1", EVENTS)
    for malformed in (
        data[:-1],
        data.replace(b"op1", b"bad actor"),
        data.replace(b"denied", b"unknown"),
        data.replace(b"110", b"0110"),
        data + b"\xff\n",
        b"a" * (2**21 + 1),
    ):
        with pytest.raises(DurableError) as caught:
            verify(
                malformed, replace(anchor, sha256=hashlib.sha256(malformed).hexdigest())
            )
        assert "bad actor" not in str(caught.value)
    with pytest.raises(DurableError):
        verify(data, replace(anchor, sha256=""))
    with pytest.raises(DurableError):
        verify(data, replace(anchor, first=True))


def test_validation_and_batch_bounds() -> None:
    for event in (
        replace(EVENTS[0], sequence=True),
        replace(EVENTS[0], observed_at=-1),
        replace(EVENTS[0], actor="op\n2"),
        replace(EVENTS[0], action=""),
        replace(EVENTS[0], target="a" * 101),
        replace(EVENTS[0], outcome="unknown"),
    ):
        with pytest.raises(DurableError, match="INVALID_AUDIT"):
            seal("lab", "c1", (event,))
    for ws, cutover in (("", "c1"), ("lab", "bad,cutover")):
        with pytest.raises(DurableError):
            seal(ws, cutover, EVENTS)
    events = tuple(replace(EVENTS[0], sequence=i + 1) for i in range(4096))
    assert verify(*seal("lab", "c1", events)) == events
    for invalid in ((), events + EVENTS):
        with pytest.raises(DurableError):
            seal("lab", "c1", invalid)


def test_archive_round_trip_and_policy(tmp_path: Path) -> None:
    data, anchor = seal("lab", "c1", EVENTS)
    assert seal("lab", "c1", EVENTS) == (data, anchor)
    source, archive = tmp_path / "live", tmp_path / "archive"
    source.write_bytes(data)
    for now, held, allowed in (
        (139, False, False),
        (140, False, True),
        (141, True, False),
    ):
        assert (
            archive_eligible(data, anchor, now=now, retention_seconds=10, held=held)
            is allowed
        )
    for duration, hold in ((-1, False), (0, False), (True, False), (1, 0)):
        with pytest.raises(DurableError):
            archive_eligible(
                data, anchor, now=140, retention_seconds=duration, held=cast(bool, hold)
            )
    archive.write_bytes(source.read_bytes())
    assert verify(archive.read_bytes(), anchor) == EVENTS
    archive.write_bytes(data.replace(b"key3", b"key4"))
    with pytest.raises(DurableError, match="AUDIT_ALTERED"):
        archive_eligible(
            archive.read_bytes(), anchor, now=140, retention_seconds=10, held=False
        )
    assert source.read_bytes() == data


def test_independently_expected_interval() -> None:
    a, b, c = (seal("lab", "c1", (event,)) for event in EVENTS)
    verify_batches("lab", "c1", (a, b, c), first=8, last=10)
    for missing in ((), (a, b), (b, c), (a, c), (a, c, b), (a, b, b, c)):
        with pytest.raises(DurableError, match="AUDIT_GAP"):
            verify_batches("lab", "c1", missing, first=8, last=10)
    for ws, cutover in (("lab", "old"), ("other", "c1")):
        mixed = (a, seal(ws, cutover, (EVENTS[1],)), c)
        with pytest.raises(DurableError, match="AUDIT_ALTERED"):
            verify_batches("lab", "c1", mixed, first=8, last=10)
    with pytest.raises(DurableError, match="INVALID_AUDIT"):
        verify_batches("lab", "c1", (a,) * 129, first=8, last=10)
