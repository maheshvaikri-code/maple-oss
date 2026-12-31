# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Workflow journal integration tests on a private, ephemeral Unix socket."""

from __future__ import annotations

import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from typing import Iterator
from uuid import uuid4

import pytest

from maple.durable import Database, DurableError
from maple.timetravel._store_v2 import Store
from tests.time_travel_lab import cluster

pytestmark = pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="unprivileged PostgreSQL lab required",
)


@pytest.fixture(scope="module")
def db() -> Iterator[Database]:
    with cluster() as database:
        yield database


@pytest.fixture
def store(db: Database) -> Store:
    journal = Store(db, str(uuid4()), "alice")
    journal.install()
    return journal


@pytest.mark.parametrize("conflict", [False, True])
def test_reservation_race_and_reopen(store: Store, conflict: bool) -> None:
    gate = Barrier(2, timeout=10)

    def compete(index: int) -> tuple[int, str] | None:
        peer = replace(store, db=replace(store.db))
        peer.install()
        gate.wait()
        try:
            uid, prior = peer.reserve("once", {"choice": index})
        except RuntimeError:
            return None
        assert prior is None
        return index, uid

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(compete, [0, int(conflict)]))
    (winner,) = [item for item in results if item]
    index, uid = winner
    reopened = replace(store, db=replace(store.db))
    assert reopened.lookup("once")["pending"]
    assert reopened.list() == [reopened.lookup("once")]
    with pytest.raises(RuntimeError):
        reopened.reserve("once", {"choice": index})
    with pytest.raises(RuntimeError):
        reopened.archive(uid)
    with pytest.raises(RuntimeError):
        replace(store, actor="bob").finish(uid, {})
    payload = {"state": ["☃"]}
    record = store.finish(uid, payload)
    payload["state"].clear()
    assert record["payload"]["state"] == ["☃"]
    assert reopened.reserve("once", {"choice": index}) == (uid, record)
    with pytest.raises(RuntimeError):
        reopened.reserve("once", {"choice": 1 - index})
    with pytest.raises(RuntimeError):
        reopened.finish(uid, {})
    assert [e["action"] for e in store.audit()] == ["reserve", "finish"]


def test_lineage_and_isolation(store: Store) -> None:
    uid, _ = store.reserve("seed", {"secret": "synthetic"})
    original = store.finish(uid, {"a": 1})
    foreign = replace(store, tenant=str(uuid4()))
    with pytest.raises(LookupError):
        foreign.get(uid)
    with pytest.raises(LookupError):
        foreign.reserve("child", {}, uid, original["digest"])
    assert foreign.list() == foreign.audit() == []
    assert foreign.reserve("seed", {})[0] != uid
    with pytest.raises(RuntimeError):
        store.reserve("child", {}, uid, "0" * 64)
    child, _ = store.reserve("child", {}, uid, original["digest"])
    store.archive(uid)
    branch = store.finish(child, {})
    assert branch["parent"] == uid and branch["parentDigest"] == original["digest"]
    assert store.get(uid, archived=True) == original
    assert "payload" not in store.list()[0]
    with pytest.raises(LookupError):
        store.get(uid)
    with pytest.raises(RuntimeError):
        store.reserve("sibling", {}, uid, original["digest"])
    with pytest.raises(RuntimeError):
        store.reserve("seed", {"secret": "synthetic"})
    assert "synthetic" not in str(store.audit())


def test_archive_hold_sweep_restore(store: Store) -> None:
    a, b, pending = [store.reserve(k, {})[0] for k in "abc"]
    record = store.finish(a, {})
    store.finish(b, {})
    store.hold(b, True)
    assert store.lookup("b")["held"]
    with pytest.raises(RuntimeError):
        store.archive(b)
    assert store.sweep(1) == []
    assert store.sweep(0) == [a]
    assert store.list(archived=True) == [store.lookup("a", archived=True)]
    assert {row["id"] for row in store.list()} == {pending, b}
    store.restore(a)
    assert store.get(a) == record
    store.hold(b, False)
    assert set(store.sweep(0)) == {a, b}
    assert store.sweep(0) == []


def test_lifecycle_failure_rolls_back_batch(store: Store) -> None:
    for key in ("one", "two"):
        store.finish(store.reserve(key, {})[0], {})
    before = store.audit()
    with store.db._transaction() as cur:
        cur.execute("""
            CREATE FUNCTION travel_v2.fail_second() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
              IF NEW.action='sweep' AND NEW.actor='fault' AND EXISTS (
                  SELECT 1 FROM travel_v2.events
                   WHERE tenant=NEW.tenant AND action='sweep'
              ) THEN RAISE EXCEPTION 'injected'; END IF;
              RETURN NEW;
            END $$;
            CREATE TRIGGER fault BEFORE INSERT ON travel_v2.events
              FOR EACH ROW EXECUTE FUNCTION travel_v2.fail_second();
        """)
    with pytest.raises(DurableError):
        replace(store, actor="fault").sweep(0)
    assert store.audit() == before
    assert len(store.list()) == 2 and not store.list(archived=True)


def test_immutable_and_damaged_evidence(store: Store) -> None:
    uid, _ = store.reserve("seed", {})
    store.finish(uid, {"ok": True})
    sql = """UPDATE travel_v2.runs SET payload='{}' WHERE tenant=%s AND run_id=%s"""
    with pytest.raises(DurableError):
        with store.db._transaction() as cur:
            cur.execute(sql, (store.tenant, uid))
    with store.db._transaction() as cur:
        cur.execute("ALTER TABLE travel_v2.runs DISABLE TRIGGER immutable")
        cur.execute(sql, (store.tenant, uid))
        cur.execute("ALTER TABLE travel_v2.runs ENABLE TRIGGER immutable")
    with pytest.raises(RuntimeError, match="integrity"):
        store.get(uid)
    with pytest.raises(RuntimeError, match="integrity"):
        store.reserve("seed", {})


def test_input_limits(store: Store) -> None:
    with pytest.raises(ValueError):
        store.reserve("", {})
    with pytest.raises(ValueError):
        store.reserve("bad", {"cost": float("nan")})
    with pytest.raises(ValueError):
        store.sweep(True)
    assert not store.audit()
    uid, _ = store.reserve("max", {})
    size = 4 * 1024**2 - len('{"x":""}')
    with pytest.raises(ValueError):
        store.finish(uid, {"x": "a" * (size + 1)})
    assert store.lookup("max")["pending"]
    assert len(store.finish(uid, {"x": "a" * size})["payload"]["x"]) == size


def test_simultaneous_sweeps_archive_once(store: Store) -> None:
    uid = store.reserve("one", {})[0]
    store.finish(uid, {"status": "ok"})
    gate = Barrier(2, timeout=10)

    def sweep(actor: str) -> list[str]:
        peer = replace(store, db=replace(store.db), actor=actor)
        gate.wait()
        return peer.sweep(0)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(sweep, ["alice", "bob"]))
    assert sorted(results) == [[], [uid]]
    assert [e["action"] for e in store.audit()] == ["reserve", "finish", "sweep"]


def test_key_binding_and_json_boundaries(store: Store) -> None:
    key = "request' --"
    uid, _ = store.reserve(key, {"x": 1, "y": 2})
    run = store.finish(uid, {"ok": True})
    assert store.reserve(key, {"y": 2, "x": 1}) == (uid, run)
    with pytest.raises(RuntimeError):
        replace(store, actor="bob").reserve(key, {"x": 1, "y": 2})
    with pytest.raises(ValueError):
        store.reserve("bad", {"k": {1: 2}})
    with pytest.raises(ValueError):
        store.reserve("bad", {"k": ["a" * 4096] * 2000})
    with pytest.raises(ValueError):
        store.reserve("bad", {}, uid, "invalid")
    assert store.list() == [store.lookup(key)]
