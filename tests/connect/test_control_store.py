# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Exercise the authority through independent connections to one SQLite file."""

import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
from typing import Any, Dict, Optional, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.control_store import PostgresControlStore, SQLiteControlStore


def test_faults_fail_closed(tmp_path: Path) -> None:
    def fault() -> None:
        raise ConnectError("private-driver-details")

    with pytest.raises(ConnectError, match="^control_unavailable$") as error:
        PostgresControlStore(fault).read("a", "b")
    assert error.value.__context__ is error.value.__cause__ is None
    with pytest.raises(ConnectError, match="^control_unavailable$"):
        SQLiteControlStore(tmp_path / "db").rows("a")


@pytest.mark.parametrize(
    "bad",
    [
        "null",
        "[]",
        '{"k":1,"k":2}',
        '{"bad":NaN}',
        '{"bad":1e999}',
        "{",
        '{"tenant":"other"}',
        '{"operation":"other"}',
    ],
)
def test_corruption_prevents_callback(tmp_path: Path, bad: str) -> None:
    path = tmp_path / "db"
    store = SQLiteControlStore(path)
    store.initialize()
    with closing(sqlite3.connect(path)) as db:
        db.execute("INSERT INTO maple_connect_controls VALUES ('a','b',?)", (bad,))
        db.commit()
    with pytest.raises(ConnectError, match="^control_unavailable$"):
        store.transact("a", "b", lambda current, now: pytest.fail("corrupt policy"))
    with pytest.raises(ConnectError, match="^control_unavailable$"):
        store.rows("a")


def test_rollback_and_bounds(tmp_path: Path) -> None:
    store = SQLiteControlStore(tmp_path / "db")
    store.initialize()
    doc = {"k": "x" * (2**20 - 8)}
    store.transact("a", "b", lambda current, now: (doc, None))

    def reject(current: Optional[Dict[str, Any]], now: float) -> Tuple[None, None]:
        assert current is not None
        current.clear()
        raise ConnectError("conflict")

    with pytest.raises(ConnectError, match="^conflict$"):
        store.transact("a", "b", reject)
    invalid: Any
    for invalid in ({"k": doc["k"] + "x"}, {"k": float("inf")}, {1: "bad"}):
        with pytest.raises(ConnectError, match="^control_unavailable$"):
            store.transact("a", "b", lambda current, now: (invalid, None))
    assert store.read("a", "b") == doc


def test_independent_writers_serialize_creation_and_mutation(tmp_path: Path) -> None:
    path = tmp_path / "db"
    store = SQLiteControlStore(path)
    store.initialize()
    barrier = Barrier(8, timeout=10)

    def increment(
        current: Optional[Dict[str, Any]], now: float
    ) -> Tuple[Dict[str, Any], int]:
        assert isinstance(now, float) and now > 1_000_000_000
        n = int(current["n"]) + 1 if current else 1
        return {"n": n}, n

    def worker(_: int) -> int:
        barrier.wait()
        return SQLiteControlStore(path).transact("a", "b", increment)

    with ThreadPoolExecutor(8) as pool:
        assert sorted(pool.map(worker, range(8))) == list(range(1, 9))
    assert store.read("a", "b") == {"n": 8}


def test_isolated_sorted_detached_and_removable(tmp_path: Path) -> None:
    store = SQLiteControlStore(tmp_path / "db")
    store.initialize()
    name = "b' OR 1=1 --"
    for tenant, key in (("a", name), ("b", name), ("a", "a")):
        store.transact(tenant, key, lambda current, now: ({"k": [key]}, None))
    store.initialize()
    rows = store.rows("a")
    assert rows == [{"k": ["a"]}, {"k": [name]}]
    rows[1]["k"].clear()
    assert store.read("a", name) == {"k": [name]}
    store.transact("a", name, lambda current, now: (None, None))
    assert store.read("a", name) is None
    assert store.read("b", name) == {"k": [name]}


def test_tenant_capacity_allows_updates(tmp_path: Path) -> None:
    path = tmp_path / "db"
    store = SQLiteControlStore(path)
    store.initialize()
    with closing(sqlite3.connect(path)) as db:
        db.executemany(
            "INSERT INTO maple_connect_controls VALUES ('a',?, '{}')",
            [(str(i),) for i in range(1024)],
        )
        db.commit()
    with pytest.raises(ConnectError, match="^control_unavailable$"):
        store.transact("a", "extra", lambda current, now: ({}, None))
    store.transact("a", "0", lambda current, now: ({"updated": True}, None))
    store.transact("b", "extra", lambda current, now: ({}, None))
    assert len(store.rows("a")) == 1024
    assert store.rows("b") == [{}]


def test_authority_snapshot_and_private_file(tmp_path: Path) -> None:
    path = tmp_path / "private"
    store = SQLiteControlStore(path)
    store.initialize()
    before = store.transact("a", "b", lambda current, now: ({"ok": True}, now))
    rows, now = store.snapshot("a")
    assert rows == [{"ok": True}]
    assert now >= before
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o600
        link = tmp_path / "link"
        link.symlink_to(path)
        with pytest.raises(ConnectError, match="^control_unavailable$"):
            SQLiteControlStore(link).initialize()
        path.chmod(0o666)
        with pytest.raises(ConnectError, match="^control_unavailable$"):
            store.snapshot("a")


def test_second_connection_does_not_release_active_writer_lock(tmp_path: Path) -> None:
    path = tmp_path / "db"
    store = SQLiteControlStore(path)
    store.initialize()
    probe = """
import sqlite3, sys
db = sqlite3.connect(sys.argv[1], timeout=0)
try:
    db.execute("BEGIN IMMEDIATE")
except sqlite3.OperationalError as exc:
    if "locked" in str(exc):
        sys.exit(0)
    raise
sys.exit(1)
"""

    def check(current: Optional[Dict[str, Any]], now: float) -> Tuple[None, int]:
        store.read("a", "b")
        return (
            None,
            subprocess.run(
                [sys.executable, "-c", probe, str(path)], timeout=5
            ).returncode,
        )

    assert store.transact("a", "b", check) == 0
