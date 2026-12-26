# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""File-backed, synthetic governance evidence checks."""

from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from maple.security import _governance_journal
from maple.security._governance_journal import AuditJournal
from maple.security.access_policy import Permission

_REQUEST = Permission(
    "private-tenant",
    "private-user",
    "private-client",
    "GET",
    ("v1", "private-route"),
    "private-scope",
)
_KEY = b"synthetic-test-data-" * 2


def _open(
    path: Path,
    tenant: str = _REQUEST.tenant,
    key: bytes = _KEY,
    retention: int = 60,
    capacity: int = 2,
) -> AuditJournal:
    return AuditJournal(
        path, tenant=tenant, key=key, retention_seconds=retention, capacity=capacity
    )


def _write(
    journal: AuditJournal,
    request: Permission = _REQUEST,
    *,
    version: int = 1,
    outcome: str = "allowed",
    classification: str = "restricted",
    reviewed: bool = True,
) -> bool:
    return journal.record(
        request,
        version=version,
        outcome=outcome,
        classification=classification,
        reviewed=reviewed,
    )


def test_journal_rejects_store_loss(tmp_path: Path) -> None:
    path = tmp_path / "journal #1"
    journal = _open(path)
    assert _write(journal)
    backup = path.rename(tmp_path / "backup")
    assert not _write(journal)
    assert not path.exists()
    path.symlink_to(backup)
    assert not _write(journal)
    with pytest.raises(ValueError):
        _open(path)
    assert len(_open(backup).snapshot()) == 1


def test_journal_rejects_schema_drift(tmp_path: Path) -> None:
    path = tmp_path / "journal"
    journal = _open(path)
    with closing(sqlite3.connect(path)) as db:
        db.execute(
            "CREATE TRIGGER discard BEFORE INSERT ON decisions "
            "BEGIN SELECT RAISE(IGNORE); END"
        )
        assert not _write(journal)
        with pytest.raises(ValueError):
            _open(path)
        db.execute("DROP TRIGGER discard")
        db.execute("DROP INDEX expiry")
    assert not _write(journal)
    with pytest.raises(ValueError):
        journal.snapshot()


def test_journal_rejects_configuration_drift(tmp_path: Path) -> None:
    path = tmp_path / "journal"
    journal = _open(path)
    assert _write(journal)
    original = path.read_bytes()
    with pytest.raises(ValueError):
        _open(path, tenant="other")
    with pytest.raises(ValueError):
        _open(path, key=b"x" * 32)
    with pytest.raises(ValueError):
        _open(path, retention=1)
    with pytest.raises(ValueError):
        _open(path, capacity=3)
    assert path.read_bytes() == original


def test_journal_rejects_invalid_inputs(tmp_path: Path) -> None:
    path = tmp_path / "journal"
    with pytest.raises(ValueError):
        _open(path, tenant="*")
    with pytest.raises(ValueError):
        _open(path, key=b"x" * 31)
    with pytest.raises(ValueError):
        _open(path, retention=True)
    with pytest.raises(ValueError):
        _open(path, capacity=0)
    assert not path.exists()
    journal = _open(path)
    original = path.read_bytes()
    assert not _write(journal, replace(_REQUEST, tenant="other"))
    assert not _write(journal, version=True)
    assert not _write(journal, version=0)
    assert not _write(journal, version=2**63)
    assert not _write(journal, outcome="private-error")
    assert not _write(journal, classification="private-error")
    assert journal.snapshot() == ()
    assert path.read_bytes() == original


def test_journal_pseudonyms_survive_restart(tmp_path: Path) -> None:
    path = tmp_path / "journal"
    journal = _open(path)
    assert _write(journal)
    (first,) = journal.snapshot()
    reopened = _open(path)
    assert _write(
        reopened, version=2, outcome="denied", classification="unknown", reviewed=False
    )
    before, after = reopened.snapshot()
    assert before == first
    assert after == replace(
        first,
        sequence=2,
        timestamp=after.timestamp,
        version=2,
        outcome="denied",
        classification="unknown",
        reviewed=False,
    )
    assert first.reviewed is True and after.reviewed is False
    assert first.actor_tag != first.resource_tag
    assert _KEY not in path.read_bytes()
    assert b"private-" not in path.read_bytes()
    assert "private-" not in repr(first)
    other = _open(tmp_path / "other", tenant="other")
    assert _write(other, replace(_REQUEST, tenant="other"))
    (different,) = other.snapshot()
    assert different.actor_tag != first.actor_tag
    assert different.resource_tag != first.resource_tag


def test_journal_retention_and_capacity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 100
    monkeypatch.setattr(_governance_journal, "time", lambda: now)
    journal = _open(tmp_path / "journal")
    assert _write(journal)
    now = 101
    assert _write(journal)
    now = 159
    assert not _write(journal)
    assert [row.timestamp for row in journal.snapshot()] == [100, 101]
    now = 160
    assert _write(journal)
    assert [row.sequence for row in journal.snapshot()] == [2, 3]
    now = 161
    assert journal.maintain() == 1
    assert journal.maintain() == 0
    now = 220
    assert journal.snapshot() == ()
    assert _write(journal)
    assert journal.snapshot()[0].sequence == 4


def test_journal_serializes_capacity(tmp_path: Path) -> None:
    path = tmp_path / "journal"
    journals = [_open(path), _open(path)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(_write, journals * 4)) == 2
    assert [row.sequence for row in journals[0].snapshot()] == [1, 2]
