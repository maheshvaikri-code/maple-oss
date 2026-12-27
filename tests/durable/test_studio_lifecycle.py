"""Disposable PostgreSQL authority per lifecycle scenario."""

from __future__ import annotations

import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError
from tools._studio_leases import Busy
from tools._studio_lifecycle import Life
from tools._studio_pg_scheduler import Paused

pytestmark = pytest.mark.durable

A, B = "a" * 32, "b" * 32
TOKEN = secrets.token_hex(32)
HOST = dict(tenant="a", skill="square", slots=1)
POLICY = dict(
    hosts=dict(east=HOST, west=HOST, north=HOST), quotas=dict(a=2), attempts=2
)
JOB = dict(id="first", tenant="a", skill="square", value=1)


@pytest.fixture
def db(durable_db: Database) -> Database:
    name = "life_" + uuid4().hex
    with closing(durable_db.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute(f'CREATE DATABASE "{name}"')
    return replace(durable_db, database=name)


@pytest.fixture
def life(db: Database) -> Life:
    lab = Life(db, "a", "lab")
    lab.install(POLICY, "local", TOKEN)
    return lab


def decide(life: Life, action: str) -> None:
    version = life.report()["version"]
    life.command("author", A, dict(op="life_" + action, version=version))
    life.command("reviewer", B, dict(op="life_approve", version=version + 1))


def test_private_scope_and_install(db: Database) -> None:
    lab = Life(db, "a", "lab")
    for policy in (
        dict(POLICY, quotas=dict(a=1, b=2)),
        dict(POLICY, hosts=dict(a=dict(HOST, slots=2))),
    ):
        with pytest.raises(ValueError):
            lab.install(policy, "local", TOKEN)
    lab.install(POLICY, "local", TOKEN)
    with pytest.raises(ValueError):
        lab.install(POLICY, "local", TOKEN)
    assert lab.policy() == POLICY
    for scope in (("b", "lab"), ("a", "prod")):
        with pytest.raises(ValueError):
            Life(db, *scope).policy()
    with pytest.raises(DurableError, match="FORBIDDEN"):
        Life(replace(db, user="maple_test_client"), "a", "lab").report()
    assert lab.report() == dict(
        version=0,
        paused=False,
        revoked=False,
        staged=False,
        pending=None,
        generation=1,
        epoch=0,
        live=False,
        queued=0,
        running=0,
        done=0,
        failed=0,
        events=[],
    )


def test_submissions(life: Life) -> None:
    for invalid in (
        [],
        [JOB] * 2,
        [dict(JOB, skill="double")],
        [dict(JOB, tenant="b")],
        [dict(JOB, value=True)],
        [dict(JOB, id=f"j{i}") for i in range(257)],
    ):
        with pytest.raises(ValueError):
            life.submit("one", invalid)
    jobs = [dict(JOB, id=f"j{i}") for i in range(256)]
    life.submit("one", jobs)
    for i in range(127):
        life.submit(str(i), [JOB])
    life.submit("one", jobs)
    with pytest.raises(ValueError):
        life.submit("one", jobs[::-1])
    with pytest.raises(ValueError):
        life.submit("overflow", [JOB])
    assert life.report()["queued"] == 383


def test_races_and_expiration(db: Database, life: Life) -> None:
    barrier = Barrier(2)

    def compete(owner: str) -> bool:
        barrier.wait(timeout=5)
        try:
            assert Life(db, "a", "lab").acquire(owner, TOKEN, "local", 60) == 1
            return True
        except Busy:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        wins = list(pool.map(compete, [A, B]))
    assert wins.count(True) == 1
    owner, other = (A, B) if wins[0] else (B, A)
    assert life.acquire(owner, TOKEN, "local", 60) == 1
    life.submit("one", [JOB])
    first = life.claim(owner, 1)
    assert first
    with db._transaction() as cur:
        cur.execute("UPDATE maple_lifecycle.ledger SET expires=clock_timestamp()")
    with pytest.raises(RuntimeError):
        life.authorize(owner, 1, first)
    with db._transaction() as cur:
        cur.execute("SELECT clock>=expires FROM maple_lifecycle.ledger")
        assert cur.fetchone()[0]
    assert life.acquire(other, TOKEN, "local", 60) == 2
    with pytest.raises(RuntimeError):
        life.finish(owner, 1, first, True)
    second = life.claim(other, 2)
    assert second and second["attempt"] == 2 and second["host"] != first["host"]
    with db._transaction() as cur:
        cur.execute("UPDATE maple_lifecycle.ledger SET expires=clock_timestamp()")
    assert life.acquire(other, TOKEN, "local", 60) == 3
    assert life.report()["failed"] == 1
    with db._transaction() as cur:
        cur.execute(
            "UPDATE maple_lifecycle.ledger SET clock=clock_timestamp()+interval '1 day'"
        )
    with pytest.raises(RuntimeError, match="backwards"):
        life.acquire(other, TOKEN, "local", 60)


def test_claim_quota_and_exact_settlement(life: Life) -> None:
    life.submit("one", [JOB, dict(JOB, id="second")])
    life.submit("two", [JOB])
    assert life.acquire(A, TOKEN, "local", 60) == 1
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = list(pool.map(lambda _: life.claim(A, 1), range(3)))
    assert tasks.count(None) == 1
    first, second = [t for t in tasks if t]
    assert first["host"] != second["host"]
    for bad in (
        dict(first, value=True),
        dict(first, attempt=True),
        dict(first, extra=1),
        dict(first, batch="two"),
        dict(first, id="unknown"),
    ):
        with pytest.raises(ValueError):
            life.authorize(A, 1, bad)
        with pytest.raises(ValueError):
            life.finish(A, 1, bad, True)
    life.authorize(A, 1, first)
    life.finish(A, 1, first, False)
    retry = life.claim(A, 1)
    assert retry and retry["host"] not in {first["host"], second["host"]}
    life.finish(A, 1, retry, True)
    with pytest.raises(ValueError):
        life.finish(A, 1, retry, True)
    decide(life, "pause")
    with pytest.raises(Paused):
        life.authorize(A, 1, second)
    with pytest.raises(Paused):
        life.claim(A, 1)
    life.finish(A, 1, second, True)
    decide(life, "resume")
    last = life.claim(A, 1)
    assert last and last["batch"] == "two"
    life.finish(A, 1, last, True)
    life.submit("two", [JOB])
    assert life.claim(A, 1) is None and life.report()["done"] == 3


def test_revoke_rotate_and_reuse(life: Life) -> None:
    new = secrets.token_hex(32)
    for token, binding, ttl in (
        (new, "local", 60),
        (TOKEN, "embedded", 60),
        (TOKEN, "local", True),
        (TOKEN, "local", 61),
    ):
        with pytest.raises(ValueError):
            life.acquire(A, token, binding, ttl)
    with pytest.raises(ValueError):
        decide(life, "rotate")
    life.acquire(A, TOKEN, "local", 60)
    life.submit("one", [JOB])
    task = life.claim(A, 1)
    assert task
    life.stage(new)
    with pytest.raises(ValueError):
        life.stage(secrets.token_hex(32))
    decide(life, "pause")
    decide(life, "revoke")
    with pytest.raises(RuntimeError):
        life.finish(A, 1, task, True)
    with pytest.raises(ValueError):
        life.acquire(A, TOKEN, "local", 60)
    decide(life, "rotate")
    report = life.report()
    assert report["paused"] and not report["live"] and not report["revoked"]
    assert report["generation"] == 2 and not report["staged"]
    for token in (TOKEN, new):
        with pytest.raises(ValueError):
            life.stage(token)
        assert token not in str(report)
    with pytest.raises(ValueError):
        life.acquire(A, TOKEN, "local", 60)
    assert life.acquire(B, new, "local", 60) == 2
    life.stage(secrets.token_hex(32))
    decide(life, "rotate")
    with pytest.raises(RuntimeError):
        life.claim(B, 2)


def test_dual_control_expiry_and_history(db: Database, life: Life) -> None:
    request = dict(op="life_pause", version=0)
    vote = dict(op="life_approve", version=1)
    for bad in (
        dict(request, version=False),
        dict(request, op="life_resume"),
        dict(request, extra=True),
    ):
        with pytest.raises(ValueError):
            life.command("author", A, bad)
    life.command("author", A, request)
    for role, member, body in (
        ("author", B, vote),
        ("reviewer", A, vote),
        ("reviewer", B, dict(vote, version=0)),
        ("author", B, dict(request, version=1)),
    ):
        with pytest.raises(ValueError):
            life.command(role, member, body)
    with db._transaction() as cur:
        cur.execute("UPDATE maple_lifecycle.ledger SET deadline=clock_timestamp()")
    with pytest.raises(ValueError):
        life.command("reviewer", B, vote)
    assert life.report()["events"][0]["action"] == "expire_pause"
    for version in range(2, 22, 2):
        life.command("author", A, dict(request, version=version))
        life.command("reviewer", B, dict(op="life_reject", version=version + 1))
    events = life.report()["events"]
    assert [e["version"] for e in events] == list(range(22, 2, -1))
    assert all(
        e.keys() == {"action", "version", "at"} and type(e["at"]) is int for e in events
    )
    with db._transaction() as cur:
        cur.execute("SELECT actor FROM maple_lifecycle.events ORDER BY version")
        assert [r[0] for r in cur.fetchall()] == [A, "system"] + [A, B] * 10


def test_unstarted_reservation_replay_after_pause(life: Life) -> None:
    life.submit("one", [JOB])
    epoch = life.acquire(A, TOKEN, "local", 60)
    held = life.claim(A, epoch)
    assert held
    decide(life, "pause")
    with pytest.raises(Paused):
        life.authorize(A, epoch, held)
    life.defer(A, epoch, held)
    decide(life, "resume")
    next_task = life.claim(A, epoch)
    assert next_task and next_task["attempt"] > held["attempt"]
    with pytest.raises(ValueError):
        life.finish(A, epoch, held, True)
    life.finish(A, epoch, next_task, False)
    last = life.claim(A, epoch)
    assert last
    life.finish(A, epoch, last, False)
    assert life.report()["failed"] == 1


def test_busy_peer_preserves_expired_vote(db: Database, life: Life) -> None:
    life.acquire(A, TOKEN, "local", 60)
    life.command("author", A, dict(op="life_pause", version=0))
    with db._transaction() as cur:
        cur.execute("UPDATE maple_lifecycle.ledger SET deadline=clock_timestamp()")
    with pytest.raises(Busy):
        life.acquire(B, TOKEN, "local", 60)
    with db._transaction() as cur:
        cur.execute("SELECT version,pending FROM maple_lifecycle.ledger")
        assert tuple(cur.fetchone()) == (2, None)


def test_release_requires_empty_owned_wave(life: Life) -> None:
    epoch = life.acquire(A, TOKEN, "local", 60)
    life.submit("one", [JOB])
    task = life.claim(A, epoch)
    assert task
    with pytest.raises(RuntimeError):
        life.release(A, epoch)
    with pytest.raises(RuntimeError):
        life.release(B, epoch)
    life.finish(A, epoch, task, True)
    life.release(A, epoch)
    assert not life.report()["live"]
    with pytest.raises(RuntimeError):
        life.renew(A, epoch, 20)
    next_epoch = life.acquire(B, TOKEN, "local", 60)
    assert next_epoch == epoch + 1
    with pytest.raises(RuntimeError):
        life.release(A, epoch)
    life.renew(B, next_epoch, 20)
    assert life.report()["live"]


def test_retry_reaches_third_host_and_new_jobs_share_capacity(db: Database) -> None:
    life = Life(db, "a", "lab")
    life.install(dict(POLICY, quotas={"a": 1}, attempts=3), "local", TOKEN)
    epoch = life.acquire(A, TOKEN, "local", 60)
    life.submit("single", [JOB])
    chosen = []
    for _ in range(3):
        task = life.claim(A, epoch)
        assert task
        chosen.append(task["host"])
        life.finish(A, epoch, task, task["host"] == "west")
    assert chosen == ["east", "north", "west"]
    assert life.report()["done"] == 1
    life.submit("later", [dict(JOB, id=f"x{i}") for i in range(3)])
    chosen = []
    for _ in range(3):
        task = life.claim(A, epoch)
        assert task
        chosen.append(task["host"])
        life.finish(A, epoch, task, True)
    assert set(chosen) == {"east", "north", "west"}
