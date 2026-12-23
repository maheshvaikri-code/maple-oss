"""Assignment recovery on an isolated authority with independent login sessions."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from time import monotonic
from uuid import uuid4

import pytest

from maple.durable.coordination import Coordination, Entry, install_coordination
from maple.durable.db import Database, DurableError
from maple.durable.succession import Succession, configure_successor, install_succession

pytestmark = pytest.mark.durable


@pytest.fixture
def assignment(durable_db: Database) -> tuple[Coordination, Coordination]:
    install_coordination(durable_db)
    install_succession(durable_db)
    ws = "lab-" + uuid4().hex
    a = Coordination(replace(durable_db, user="maple_test_worker"), ws)
    b = Coordination(replace(durable_db, user="maple_test_client"), ws)
    for login in (a.db.user, b.db.user, "maple_test_approver"):
        durable_db.grant(login, ws, "worker", "coordination")
    a.checkpoint("job", "started", expected=0)
    configure_successor(durable_db, ws, "job", a.db.user, b.db.user)
    return a, b


def revoke(owner: Database, a: Coordination) -> None:
    with owner._transaction() as cur:
        cur.execute(
            """DELETE FROM maple_v1.grants WHERE principal=%s AND workspace=%s
            AND role_name='worker' AND capability='coordination'""",
            (a.db.user, a.workspace),
        )
        assert cur.rowcount == 1


def test_only_configured_login_can_recover_after_loss(
    assignment: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    a, b = assignment
    ws = a.workspace
    scan = Succession(b.db, ws)
    other = replace(b.db, user="maple_test_approver")
    with pytest.raises(DurableError, match="UNTRUSTED_SCHEMA"):
        install_succession(a.db)
    with pytest.raises(DurableError, match="UNTRUSTED_SCHEMA"):
        configure_successor(other, ws, "job", a.db.user, other.user)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        with other._transaction() as cur:
            cur.execute("SELECT * FROM maple_v1.succession_rules")
    with pytest.raises(DurableError, match="STALE_VERSION"):
        configure_successor(durable_db, ws, "job", b.db.user, other.user)
    with pytest.raises(DurableError, match="INVALID_OPERATION"):
        configure_successor(durable_db, ws, "job", a.db.user, a.db.user)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        configure_successor(durable_db, ws, "job", a.db.user, "absent")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        b.db.call("recover_work", "other-" + ws)
    assert scan.recover() == []
    a.checkpoint("job", {"page": 3}, expected=1)
    revoke(durable_db, a)
    assert Succession(other, ws).recover() == []
    revoke(durable_db, b)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        b.db.call("recover_work", ws)
    durable_db.grant(b.db.user, ws, "worker", "coordination")
    install_succession(durable_db)
    start = Barrier(2, timeout=10)

    def poll() -> list[str]:
        start.wait()
        return scan.recover()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [pool.submit(poll) for _ in range(2)]
        assert sorted(f.result() for f in results) == [[], ["job"]]
    assert scan.recover() == []
    assert b.work("job") == Entry(3, {"page": 3}, b.db.user)
    with durable_db._transaction() as cur:
        cur.execute(
            """SELECT version,actor,owner FROM maple_v1.coordination_versions
            WHERE workspace=%s ORDER BY version""",
            (ws,),
        )
        assert [tuple(row) for row in cur.fetchall()] == [
            (1, a.db.user, a.db.user),
            (2, a.db.user, a.db.user),
            (3, b.db.user, b.db.user),
        ]
    durable_db.grant(a.db.user, ws, "worker", "coordination")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        a.checkpoint("job", "late", expected=3)


def test_rule_expires_on_handoff_and_scan_drains_pages(
    assignment: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    a, b = assignment
    a.handoff("job", b.db.user, expected=1)
    b.handoff("job", a.db.user, expected=2)
    keys = [f"job-{i:02}" for i in range(33)]
    for key in keys:
        a.checkpoint(key, True, expected=0)
        configure_successor(durable_db, a.workspace, key, a.db.user, b.db.user)
    revoke(durable_db, a)
    scan = Succession(b.db, a.workspace)
    assert scan.recover() == keys[:32]
    assert scan.recover() == keys[32:]
    assert scan.recover() == []
    assert b.work("job") == Entry(3, "started", a.db.user)


def test_stale_snapshot_cannot_bypass_regrant(
    assignment: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    a, b = assignment
    revoke(durable_db, a)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        with b.db._transaction() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            cur.execute("SELECT 1")
            durable_db.grant(a.db.user, a.workspace, "worker", "coordination")
            cur.execute("SELECT maple_v1.recover_work(%s)", (a.workspace,))
    assert Succession(b.db, b.workspace).recover() == []
    assert b.work("job") == Entry(1, "started", a.db.user)


def test_suspend_and_concurrent_regrant(
    assignment: tuple[Coordination, Coordination], durable_db: Database
) -> None:
    a, b = assignment
    scan = Succession(b.db, b.workspace)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with durable_db._transaction() as cur:
            cur.execute(
                """UPDATE maple_v1.succession_rules SET enabled=false
                WHERE workspace=%s AND item='job'""",
                (a.workspace,),
            )
        revoke(durable_db, a)
        assert scan.recover() == []
        durable_db.grant(a.db.user, a.workspace, "worker", "coordination")
        configure_successor(durable_db, a.workspace, "job", a.db.user, b.db.user)
        revoke(durable_db, a)
        with durable_db._transaction() as cur:
            cur.execute(
                "INSERT INTO maple_v1.grants VALUES (%s,%s,'worker','coordination')",
                (a.db.user, a.workspace),
            )
            future = pool.submit(scan.recover)
            # Confirm the poll is waiting on this regrant before committing it.

            end = monotonic() + 2
            while monotonic() < end:
                cur.execute(
                    """SELECT 1 FROM pg_locks WHERE NOT granted AND mode='ShareLock'
                    AND relation='maple_v1.grants'::regclass"""
                )
                if cur.fetchone():
                    break
            else:
                pytest.fail("poll failed to wait on grant mutation")
        assert future.result() == []
    assert b.work("job") == Entry(1, "started", a.db.user)
