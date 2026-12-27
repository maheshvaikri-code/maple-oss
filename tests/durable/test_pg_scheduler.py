"""Real PostgreSQL scheduling transactions, each test in its own disposable DB."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError
from tools._studio_leases import Busy
from tools._studio_pg_scheduler import Paused, PgLedger
from tools._studio_placement import advance, initial

pytestmark = pytest.mark.durable

A, B = "a" * 32, "b" * 32
HOST = dict(tenant="a", skill="square", slots=1)
POLICY = dict(hosts=dict(east=HOST, west=HOST), quotas=dict(a=1), attempts=2)
QUEUED = initial(POLICY, [dict(id="first", tenant="a", skill="square", value=17)])
RUNNING = advance(QUEUED, ["east"], {})


@pytest.fixture
def db(durable_db: Database) -> Database:
    name = "scheduler_" + uuid4().hex
    with closing(durable_db.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute(f'CREATE DATABASE "{name}"')
    return replace(durable_db, database=name)


@pytest.fixture
def ledger(db: Database) -> PgLedger:
    authority = PgLedger(db, "one", "lab")
    authority.install()
    return authority


def test_scope_permissions_and_clock(db: Database, ledger: PgLedger) -> None:
    ledger.install()
    for tenant, workspace in (("two", "lab"), ("one", "prod")):
        wrong = PgLedger(db, tenant, workspace)
        with pytest.raises(ValueError):
            wrong.install()
        with pytest.raises(ValueError):
            wrong.read()
    with pytest.raises(DurableError, match="FORBIDDEN"):
        PgLedger(replace(db, user="maple_test_client"), "one", "lab").report()
    with db._transaction() as cur:
        cur.execute(
            "UPDATE maple_scheduler.ledger SET clock=clock_timestamp()+interval '1 day'"
        )
    with pytest.raises(RuntimeError, match="backwards"):
        ledger.acquire(A, 1)


def test_race_and_takeover(db: Database, ledger: PgLedger) -> None:
    barrier = Barrier(2)

    def contend(owner: str) -> bool:
        peer = PgLedger(db, "one", "lab")
        barrier.wait(timeout=5)
        try:
            assert peer.acquire(owner, 60) == 1
        except Busy:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        wins = list(pool.map(contend, [A, B]))
    assert wins.count(True) == 1
    winner, other = (A, B) if wins[0] else (B, A)
    assert ledger.acquire(winner, 60) == 1
    assert ledger.write(winner, 1, 0, RUNNING) == 1
    ledger.authorize(winner, 1, 1)
    for owner, epoch, rev in [(other, 1, 1), (winner, 1, 0), (winner, 2, 1)]:
        with pytest.raises(RuntimeError):
            ledger.authorize(owner, epoch, rev)
        with pytest.raises(RuntimeError):
            ledger.write(owner, epoch, rev, QUEUED)
    with db._transaction() as cur:
        cur.execute("UPDATE maple_scheduler.ledger SET expires=clock_timestamp()")
    with pytest.raises(RuntimeError):
        ledger.authorize(winner, 1, 1)
    with pytest.raises(RuntimeError):
        ledger.write(winner, 1, 1, QUEUED)
    assert ledger.acquire(other, 60) == 2
    assert ledger.read() == (1, RUNNING)
    retry = advance(RUNNING, ["west"], {})
    assert ledger.write(other, 2, 1, retry) == 2
    assert ledger.report()["quarantined"] == 1


def test_validation_and_corruption(db: Database, ledger: PgLedger) -> None:
    for ttl in (0, 61, True):
        with pytest.raises(ValueError):
            ledger.acquire(A, ttl)
    epoch = ledger.acquire(A, 60)
    for bad in ({}, dict(QUEUED, quarantine=["east"]), {"bad": "x" * 262145}):
        with pytest.raises(ValueError):
            ledger.write(A, epoch, 0, bad)
    assert ledger.read() == (0, None)
    ledger.write(A, epoch, 0, QUEUED)
    with pytest.raises(ValueError, match="Batch"):
        ledger.write(A, epoch, 1, initial(POLICY, []))
    assert ledger.read() == (1, QUEUED)
    with db._transaction() as cur:
        cur.execute(
            "UPDATE maple_scheduler.ledger SET snapshot=%s", (b'{"jobs":[],"jobs":[]}',)
        )
    with pytest.raises(ValueError):
        ledger.authorize(A, epoch, 1)
    with pytest.raises(ValueError):
        ledger.write(A, epoch, 1, RUNNING)


def test_pause_resume_and_replay(ledger: PgLedger) -> None:
    assert ledger.report() == dict(
        version=0,
        paused=False,
        pending=None,
        queued=0,
        running=0,
        done=0,
        failed=0,
        quarantined=0,
        revision=0,
    )
    request = dict(op="pool_request", version=0)
    approve = dict(op="pool_approve", version=1)
    for role, body in [
        ("reviewer", request),
        ("author", dict(request, version=False)),
        ("author", dict(request, extra=True)),
        ("author", approve),
    ]:
        with pytest.raises(ValueError):
            ledger.command(role, A, body)
    ledger.command("author", A, request)
    assert ledger.report()["pending"] == "pause"
    for role, member, action in [
        ("author", B, approve),
        ("reviewer", A, approve),
        ("reviewer", A, dict(approve, op="pool_reject")),
        ("author", B, dict(request, version=1)),
        ("reviewer", B, dict(approve, version=0)),
    ]:
        with pytest.raises(ValueError):
            ledger.command(role, member, action)
    epoch = ledger.acquire(A, 60)
    ledger.write(A, epoch, 0, RUNNING)
    ledger.command("reviewer", B, approve)
    with pytest.raises(ValueError):
        ledger.command("reviewer", B, approve)
    with pytest.raises(Paused):
        ledger.authorize(A, epoch, 1)
    with pytest.raises(Paused):
        ledger.write(A, epoch, 1, RUNNING)
    assert ledger.read() == (1, RUNNING)
    ledger.write(A, epoch, 1, advance(RUNNING, [], {"first": True}))
    ledger.command("author", A, dict(request, version=2))
    assert ledger.report() == dict(
        version=3,
        paused=True,
        pending="resume",
        queued=0,
        running=0,
        done=1,
        failed=0,
        quarantined=0,
        revision=2,
    )
    ledger.command("reviewer", B, dict(approve, version=3))
    assert not ledger.report()["paused"]
    ledger.authorize(A, epoch, 2)


def test_expiry_and_rejection(db: Database, ledger: PgLedger) -> None:
    ledger.command("author", A, dict(op="pool_request", version=0))
    with db._transaction() as cur:
        cur.execute("UPDATE maple_scheduler.ledger SET deadline=clock_timestamp()")
    with pytest.raises(ValueError):
        ledger.command("reviewer", B, dict(op="pool_approve", version=1))
    assert ledger.report()["version"] == 2
    ledger.command("author", A, dict(op="pool_request", version=2))
    ledger.command("reviewer", B, dict(op="pool_reject", version=3))
    report = ledger.report()
    assert report["version"] == 4 and report["pending"] is None and not report["paused"]


def test_refused_launch_preserves_clock_fence(db: Database, ledger: PgLedger) -> None:
    epoch = ledger.acquire(A, 60)
    with db._transaction() as cur:
        cur.execute("UPDATE maple_scheduler.ledger SET expires=clock_timestamp()")
    with pytest.raises(RuntimeError, match="Expired"):
        ledger.authorize(A, epoch, 0)
    with db._transaction() as cur:
        cur.execute("SELECT clock>=expires FROM maple_scheduler.ledger")
        assert cur.fetchone()[0] is True
