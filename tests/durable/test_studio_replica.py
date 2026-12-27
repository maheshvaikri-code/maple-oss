"""Opt-in tests of a private PostgreSQL 17 pair. No external DSN."""

from __future__ import annotations

import os
import secrets
from contextlib import closing
from pathlib import Path

import pytest

from maple.durable.db import Database, DurableError
from tools import _studio_replica as lab
from tools._studio_lifecycle import Life

pytestmark = [
    pytest.mark.durable,
    pytest.mark.skipif(
        os.getenv("MAPLE_TEST_POSTGRES") != "1",
        reason="opt in to local PostgreSQL drills",
    ),
]


def _install(db: Database) -> Life:
    authority = Life(db, "a", "studio")
    host = dict(tenant="a", skill="square", slots=1)
    authority.install(
        dict(hosts=dict(east=host), quotas=dict(a=1), attempts=2),
        "local",
        secrets.token_hex(32),
    )
    authority.submit("one", [dict(id="first", tenant="a", skill="square", value=3)])
    authority.command("author", "a" * 32, dict(op="life_pause", version=0))
    return authority


def _in_recovery(db: Database) -> bool:
    with db._transaction() as cur:
        cur.execute("SELECT pg_is_in_recovery()")
        return bool(cur.fetchone()[0])


def test_parity_failure_prevents_promotion(monkeypatch: pytest.MonkeyPatch) -> None:
    with lab.replica() as pair:
        _install(pair.primary)
        snapshot = lab._snapshot

        def missing_event(db: Database) -> dict:
            rows = snapshot(db)
            if db == pair.standby:
                rows["events"] = []
            return rows

        monkeypatch.setattr(lab, "_snapshot", missing_event)
        with pytest.raises(RuntimeError, match="parity"):
            pair.promote()
        assert _in_recovery(pair.standby)
        assert not _in_recovery(pair.primary)


def test_uncertain_shutdown_refuses_promotion(monkeypatch: pytest.MonkeyPatch) -> None:
    with lab.replica() as pair:
        _install(pair.primary)
        monkeypatch.setattr(lab, "_command", lambda *args: None)
        with pytest.raises(RuntimeError, match="shutdown"):
            pair.promote()
        assert _in_recovery(pair.standby)
        assert not _in_recovery(pair.primary)
        with pytest.raises(RuntimeError, match="already"):
            pair.promote()


def test_promotion_preserves_state_and_fences_previous_writer() -> None:
    with lab.replica() as pair:
        db = pair.primary
        assert db.unix_sock
        old = Path(db.unix_sock).parent
        expected = _install(db).report()
        assert _in_recovery(pair.standby)
        assert set(lab._snapshot(db)) == {
            "credentials",
            "ledger",
            "events",
            "batches",
            "jobs",
        }
        current = pair.promote()
        assert not _in_recovery(current)
        assert not old.exists()
        assert (old.parent / "offline" / "PG_VERSION").is_file()
        with pytest.raises(DurableError, match="UNSAFE_SOCKET"), closing(db.connect()):
            pytest.fail("old writer reachable")
        life = Life(current, "a", "studio")
        assert life.report() == expected
        life.command("reviewer", "b" * 32, dict(op="life_approve", version=1))
        assert life.report()["paused"]
        with pytest.raises(RuntimeError, match="already"):
            pair.promote()
    assert not old.parent.exists()


def test_paused_replay_refuses_promotion() -> None:
    with lab.replica() as pair:
        _install(pair.primary)
        with pair.standby._transaction() as cur:
            cur.execute("SELECT pg_wal_replay_pause()")
        with pytest.raises(RuntimeError, match="WAL replay"):
            pair.promote()
        assert _in_recovery(pair.standby)
        assert not _in_recovery(pair.primary)
