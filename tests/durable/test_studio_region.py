"""Exercise the regional readback on a disposable Unix-socket pair only."""

from __future__ import annotations

import os
import secrets
from dataclasses import replace

import pytest

from maple.durable.db import Database
from tools import _studio_replica as lab
from tools._studio_lifecycle import Life
from tools._studio_region import capture, check_peer, check_promoted

pytestmark = [
    pytest.mark.durable,
    pytest.mark.skipif(
        os.getenv("MAPLE_TEST_POSTGRES") != "1",
        reason="opt in to local PostgreSQL drills",
    ),
]


def _install(db: Database) -> None:
    life = Life(db, "a", "studio")
    host = dict(tenant="a", skill="square", slots=1)
    life.install(
        dict(hosts=dict(east=host), quotas=dict(a=1), attempts=2),
        "local",
        secrets.token_hex(32),
    )
    life.submit("one", [dict(id="first", tenant="a", skill="square", value=3)])
    life.command("author", "a" * 32, dict(op="life_pause", version=0))


def test_wrong_role_identity_replay_or_parity_denied() -> None:
    with lab.replica() as pair:
        source, peer = pair.primary, pair.standby
        _install(source)
        snap = capture(source)
        lab._await_replay(peer, snap.lsn)
        with pytest.raises(RuntimeError):
            capture(peer)
        with pytest.raises(RuntimeError):
            check_peer(source, snap)
        with pytest.raises(RuntimeError):
            check_promoted(source, snap)
        with pytest.raises(RuntimeError):
            check_promoted(peer, snap)
        for wrong in (
            replace(snap, sid="1"),
            replace(snap, timeline=9),
            replace(snap, lsn="FF/FFFFFFFF"),
            replace(snap, digest="0" * 64),
        ):
            with pytest.raises(RuntimeError):
                check_peer(peer, wrong)
        assert check_peer(peer, snap)
        with peer._transaction() as cur:
            cur.execute("SELECT pg_wal_replay_pause()")
        with pytest.raises(RuntimeError):
            check_peer(peer, snap)
        assert lab._scalar(peer, "SELECT pg_is_in_recovery()")


def test_fence_and_descendant_preserve_state_until_reopened() -> None:
    with lab.replica() as pair:
        source, peer = pair.primary, pair.standby
        _install(source)
        snap = capture(source)
        lab._await_replay(peer, snap.lsn)
        assert check_peer(peer, snap)
        lab._fence(source, pair._root / "primary")
        assert check_peer(peer, snap)
        lab._command(
            "pg_ctl", "-w", "-t", "30", "-D", str(pair._root / "standby"), "promote"
        )
        assert check_promoted(peer, snap)
        for wrong in (
            replace(snap, sid="1"),
            replace(snap, timeline=snap.timeline + 1),
            replace(snap, lsn="FF/FFFFFFFF"),
            replace(snap, digest="0" * 64),
        ):
            with pytest.raises(RuntimeError):
                check_promoted(peer, wrong)
        with pytest.raises(RuntimeError):
            capture(peer)
        with peer._transaction() as cur:
            cur.execute("SELECT nextval('maple_lifecycle.jobs_seq_seq')")
        with pytest.raises(RuntimeError, match="parity"):
            check_promoted(peer, snap)


def test_each_lifecycle_table_contributes_to_parity() -> None:
    with lab.replica() as pair:
        source, peer = pair.primary, pair.standby
        _install(source)
        snap = capture(source)
        for change in (
            "INSERT INTO maple_lifecycle.credentials VALUES (sha256('test'::bytea))",
            "UPDATE maple_lifecycle.ledger SET generation = 2 WHERE id",
            "UPDATE maple_lifecycle.events SET actor = 'test' WHERE version = 1",
            "UPDATE maple_lifecycle.batches SET digest = sha256('test'::bytea) WHERE batch = 'one'",
            "UPDATE maple_lifecycle.jobs SET value = 4 WHERE id = 'first'",
        ):
            with source._transaction() as cur:
                cur.execute(change)
            updated = capture(source)
            lab._await_replay(peer, updated.lsn)
            with pytest.raises(RuntimeError, match="parity"):
                check_peer(peer, snap)
            assert check_peer(peer, updated)
            snap = updated
