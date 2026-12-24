"""Independent, source-scoped archive windows on a local POSIX filesystem."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import pytest

from maple.durable._custody import CustodyWindow, Retention
from maple.durable.audit import Event, seal
from maple.durable.db import DurableError

EVENT = Event(8, 110, "op", "grant", "role", "allowed")
FIRST, PIN = seal("lab", "c1", (EVENT,))
SECOND, NEXT = seal("lab", "c1", (replace(EVENT, sequence=9, observed_at=120),))
DATA = (FIRST, SECOND)


def current() -> Retention:
    return Retention(now=130, retention_seconds=10, held=False)


@pytest.fixture
def window(tmp_path: Path) -> CustodyWindow:
    if os.name != "posix":
        pytest.skip("requires descriptor-relative POSIX archive operations")
    value = CustodyWindow(tmp_path.resolve(), "obs", "lab", "c1", 8, 9, (PIN, NEXT))
    value.directory.mkdir(mode=0o700)
    return value


@pytest.mark.parametrize(
    "data",
    [(), (FIRST,), DATA[::-1], DATA + (SECOND,), (FIRST, SECOND.replace(b"op", b"xx"))],
)
def test_invalid_input_writes_nothing(
    window: CustodyWindow, data: tuple[bytes, ...]
) -> None:
    with pytest.raises(DurableError):
        window.ingest(data, source="obs", policy=current)
    assert not list(window.directory.iterdir())


def test_scope_and_interval_must_match(window: CustodyWindow) -> None:
    for invalid in (
        replace(window, workspace="other"),
        replace(window, cutover="other"),
        replace(window, first=7),
        replace(window, last=10),
        replace(window, pins=(PIN, PIN)),
        replace(window, pins=(PIN,)),
    ):
        with pytest.raises(DurableError):
            invalid.ingest(DATA[: len(invalid.pins)], source="obs", policy=current)
    with pytest.raises(DurableError, match="CUSTODY_SOURCE"):
        window.ingest(DATA, source="other", policy=current)
    with pytest.raises(DurableError, match="CUSTODY_SOURCE"):
        replace(window, source="../escape").ingest(
            DATA, source="../escape", policy=current
        )
    assert not list(window.directory.iterdir())


@pytest.mark.parametrize(
    "policy",
    [
        replace(current(), held=True),
        replace(current(), now=129),
        replace(current(), retention_seconds=0),
        replace(current(), retention_seconds=2**63),
        replace(current(), now=True),
    ],
)
def test_whole_window_policy_before_writes(
    window: CustodyWindow, policy: Retention
) -> None:
    with pytest.raises(DurableError):
        window.ingest(DATA, source="obs", policy=lambda: policy)
    assert not list(window.directory.iterdir())


def test_hold_during_copy_and_resume(window: CustodyWindow) -> None:
    def live() -> Retention:
        return replace(current(), held=any(window.directory.iterdir()))

    with pytest.raises(DurableError, match="ARCHIVE_INELIGIBLE"):
        window.ingest(DATA, source="obs", policy=live)
    (first,) = window.directory.iterdir()
    inode = first.stat().st_ino
    assert first.read_bytes() == FIRST
    with pytest.raises(DurableError, match="ARCHIVE_MISSING"):
        window.check(policy=current)
    window.ingest(DATA, source="obs", policy=current)
    window.ingest(DATA, source="obs", policy=current)
    assert first.stat().st_ino == inode
    assert len(list(window.directory.iterdir())) == 2
    window.check(policy=current)
    with pytest.raises(DurableError, match="ARCHIVE_INELIGIBLE"):
        window.check(policy=live)
    assert first.read_bytes() == FIRST


def test_independent_readback_and_conflict(window: CustodyWindow) -> None:
    window.ingest(DATA, source="obs", policy=current)
    other = replace(window, source="OBS")
    other.directory.mkdir(mode=0o700)
    with pytest.raises(DurableError, match="ARCHIVE_MISSING"):
        other.check(policy=current)
    conflict, pin = seal("lab", "c1", (replace(EVENT, actor="other"),))
    with pytest.raises(DurableError, match="AUDIT_ALTERED"):
        replace(window, pins=(pin, NEXT)).ingest(
            (conflict, SECOND), source="obs", policy=current
        )
    window.check(policy=current)
    file = next(
        path for path in window.directory.iterdir() if path.read_bytes() == FIRST
    )
    file.write_bytes(conflict)
    with pytest.raises(DurableError, match="AUDIT_ALTERED"):
        window.check(policy=current)
    with pytest.raises(DurableError, match="AUDIT_ALTERED"):
        window.ingest(DATA, source="obs", policy=current)
    assert file.read_bytes() == conflict


def test_policy_rechecked_after_final_copy(window: CustodyWindow) -> None:
    def updated() -> Retention:
        complete = len(list(window.directory.iterdir())) == 2
        return replace(current(), retention_seconds=11 if complete else 10)

    with pytest.raises(DurableError, match="ARCHIVE_INELIGIBLE"):
        window.ingest(DATA, source="obs", policy=updated)
    assert {file.read_bytes() for file in window.directory.iterdir()} == set(DATA)
    window.check(policy=current)


def test_register_bounds_and_missing_policy(window: CustodyWindow) -> None:
    for pins in ((), (PIN,) * 129):
        with pytest.raises(DurableError, match="INVALID_AUDIT"):
            replace(window, pins=pins).check(policy=current)
    with pytest.raises(DurableError, match="INVALID_AUDIT_POLICY"):
        window.ingest(DATA, source="obs", policy=lambda: None)
    assert not list(window.directory.iterdir())
