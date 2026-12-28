# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private storage and lifecycle invariants for a bounded local corpus."""

from __future__ import annotations

import os
import shutil
import sqlite3
import stat
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
from typing import Any

import pytest

from maple.autonomy._corpus import Corpus

MAX = 2**63 - 1


def test_platform(tmp_path: Path) -> None:
    path = tmp_path / "db"
    if os.name != "posix":
        with pytest.raises(ValueError, match="POSIX"):
            Corpus(path, "a", "b", create=True)
        assert not path.exists()
    else:
        corpus = Corpus(path, "a", "b", create=True)
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert len(corpus.digest()) == 64


@pytest.fixture
def db(tmp_path: Path) -> Path:
    if os.name != "posix":
        pytest.skip("POSIX private storage")
    return tmp_path / "db"


def test_scope_and_recovery(db: Path) -> None:
    with pytest.raises(ValueError):
        Corpus(db, "a", "b")
    with pytest.raises(ValueError):
        Corpus(db, "a", "b", create=True, expected="0" * 64)
    assert not db.exists()
    c = Corpus(db, "a", "b", create=True)
    c.put("item", "old", ("r",), 20, 1, 0)
    before = db.read_bytes()
    for tenant, workspace in [("a", "other"), ("b", "b")]:
        with pytest.raises(ValueError):
            Corpus(db, tenant, workspace)
    with pytest.raises(ValueError):
        Corpus(db, "a", "b", create=True)
    assert db.read_bytes() == before
    snapshot = db.with_name("copy")
    shutil.copy(db, snapshot)
    c.delete("item", 2, 1)
    pin = c.digest()
    with pytest.raises(ValueError):
        Corpus(snapshot, "a", "b", expected=pin)
    assert snapshot.read_bytes() == before
    shutil.copy(db, snapshot)
    restored = Corpus(snapshot, "a", "b", expected=pin)
    assert restored.visible("r", 1) == []
    with pytest.raises(ValueError):
        restored.put("item", "new", ("r",), 20, 3, 1)


def test_visibility_replacement_expiry_and_rollback(db: Path) -> None:
    c = Corpus(db, "a", "b", create=True)
    c.put("z", "last", ("reader",), 10, 1, 0)
    c.put("a", "first", ("other", "reader"), 20, 1, 1)
    assert c.visible("read", 2) == []
    assert c.visible("reader", 2) == [("a", "first"), ("z", "last")]
    c.put("a", "changed", ("other",), 20, 2, 3)
    assert c.visible("reader", 3) == [("z", "last")]
    assert c.visible("other", 3) == [("a", "changed")]
    pin = c.digest()
    for key in ("missing", "z", "a"):
        with pytest.raises(ValueError):
            c.delete(key, 2, 10)
        assert c.digest() == pin
    with pytest.raises(ValueError):
        c.put("a", "stale", ("reader",), 20, 2, 10)
    assert c.visible("reader", 9) == [("z", "last")]
    assert c.visible("reader", 10) == []
    c = Corpus(db, "a", "b")
    with pytest.raises(ValueError):
        c.visible("reader", 9)
    with pytest.raises(ValueError):
        c.put("z", "new", ("other",), 20, 2, 10)
    c.sweep(20)
    with closing(sqlite3.connect(db)) as conn:
        rows = conn.execute(
            "SELECT key,revision,text,readers,expires_ms FROM documents ORDER BY key"
        ).fetchall()
    assert rows == [("a", 2, "", "", 0), ("z", 1, "", "", 0)]


def test_maximums_and_terminal_capacity(db: Path) -> None:
    c = Corpus(db, "a", "b", create=True)
    for i in range(255):
        c.put(str(i), "x", ("r",), 1, 1, 0)
    readers = tuple(str(i).zfill(64) for i in range(32))
    key = "_" * 64
    text = "é" * 4096
    c.put(key, text, readers, MAX, MAX - 1, 1)
    assert c.visible(readers[-1], 1) == [(key, text)]
    with pytest.raises(ValueError):
        c.put("overflow", "x", ("r",), 2, 1, 1)
    c.put(key, text, ("r",), MAX, MAX, MAX - 1)
    assert c.visible("r", MAX) == []


@pytest.mark.parametrize(
    "value", [None, 1, True, "", "bad,reader", "*", "a" * 65, "é", "\n"]
)
def test_invalid_identifiers(db: Path, value: Any) -> None:
    with pytest.raises(ValueError):
        Corpus(db, value, "b", create=True)
    with pytest.raises(ValueError):
        Corpus(db, "a", value, create=True)
    assert not db.exists()
    c = Corpus(db, "a", "b", create=True)
    with pytest.raises(ValueError):
        c.put("key", "x", (value,), 1, 1, 0)
    with pytest.raises(ValueError):
        c.put(value, "x", ("reader",), 1, 1, 0)
    with pytest.raises(ValueError):
        c.visible(value, 0)


@pytest.mark.parametrize("value", [None, True, -1, 0.1, 2**63, "1"])
def test_invalid_numbers(db: Path, value: Any) -> None:
    c = Corpus(db, "a", "b", create=True)
    pin = c.digest()
    with pytest.raises(ValueError):
        c.put("key", "x", ("r",), 10, value, 0)
    with pytest.raises(ValueError):
        c.put("key", "x", ("r",), value, 1, 0)
    with pytest.raises(ValueError):
        c.sweep(value)
    with pytest.raises(ValueError):
        c.visible("r", value)
    assert c.digest() == pin


def test_invalid_document(db: Path) -> None:
    c = Corpus(db, "a", "b", create=True)
    pin = c.digest()
    for text in ("", "  ", "é" * 4097, "\ud800"):
        with pytest.raises(ValueError):
            c.put("k", text, ("r",), 1, 1, 0)
    for readers in ((), ("a", "a"), tuple(str(i) for i in range(33))):
        with pytest.raises(ValueError):
            c.put("k", "x", readers, 1, 1, 0)
    with pytest.raises(ValueError):
        c.put("k", "x", ("r",), 1, 0, 0)
    with pytest.raises(ValueError):
        c.put("k", "x", ("r",), 1, 1, 1)
    assert c.digest() == pin


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE documents SET readers='added'",
        "UPDATE documents SET key='different'",
        "UPDATE documents SET text='substitute'",
        "UPDATE documents SET expires_ms=50",
        "UPDATE documents SET revision=9",
        "DELETE FROM documents",
        "UPDATE metadata SET watermark=1",
        "UPDATE metadata SET workspace='other'",
        "DELETE FROM metadata",
        "PRAGMA user_version=2",
        "CREATE TABLE unknown (a TEXT)",
        "CREATE TRIGGER t AFTER INSERT ON documents BEGIN SELECT 1; END",
    ],
)
def test_reject_damage_before_disclosure_or_update(db: Path, change: str) -> None:
    c = Corpus(db, "a", "b", create=True)
    c.put("k", "x", ("r",), 5, 1, 0)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute(change)
    before = db.read_bytes()
    with pytest.raises(ValueError):
        c.visible("added", 2)
    with pytest.raises(ValueError):
        c.put("new", "x", ("r",), 5, 1, 2)
    with pytest.raises(ValueError):
        c.digest()
    with pytest.raises(ValueError):
        Corpus(db, "a", "b")
    assert db.read_bytes() == before


def test_private_files_checked_on_every_call(db: Path) -> None:
    c = Corpus(db, "a", "b", create=True)
    alias = db.with_name("alias")
    alias.symlink_to(db)
    with pytest.raises(ValueError):
        Corpus(alias, "a", "b")
    db.chmod(0o640)
    with pytest.raises(ValueError):
        c.digest()
    db.chmod(0o600)
    db.parent.chmod(0o750)
    with pytest.raises(ValueError):
        c.sweep(10)
    db.parent.chmod(0o700)
    os.link(db, db.with_name("link"))
    with pytest.raises(ValueError):
        c.visible("r", 10)
    db.rename(db.with_name("moved"))
    with pytest.raises(ValueError):
        c.digest()
    assert not db.exists()
    Corpus(db, "a", "b", create=True)
    with pytest.raises(ValueError):
        c.digest()


def test_simultaneous_revision_has_one_winner(db: Path) -> None:
    handles = [Corpus(db, "a", "b", create=True), Corpus(db, "a", "b")]
    barrier = Barrier(2)

    def submit(i: int) -> bool:
        barrier.wait(timeout=5)
        try:
            handles[i].put("k", str(i), ("r",), 3, 1, 0)
        except ValueError as exc:
            assert str(exc) == "revision conflict"
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, (0, 1)))
    assert sum(results) == 1
    for c in handles:
        assert c.visible("r", 1) == [("k", str(results.index(True)))]


@pytest.mark.parametrize("data", [b"", b"damaged SQLite file"])
def test_existing_file_never_reinitialized(db: Path, data: bytes) -> None:
    db.write_bytes(data)
    db.chmod(0o600)
    for create in (True, False):
        with pytest.raises(ValueError):
            Corpus(db, "a", "b", create=create)
        assert db.read_bytes() == data


@pytest.mark.parametrize(
    "operation",
    ["create", "open", "pinned", "digest", "visible", "delete", "put", "sweep"],
)
def test_damaged_primary_index_blocks_access(db: Path, operation: str) -> None:
    corpus = Corpus(db, "a", "b", create=True)
    corpus.put("docXYZ", "test", ("r",), 5, 1, 0)
    pin = corpus.digest()
    with closing(sqlite3.connect(db)) as conn:
        page = conn.execute(
            "SELECT rootpage FROM sqlite_master "
            "WHERE type='index' AND tbl_name='documents'"
        ).fetchone()[0]
        size = conn.execute("PRAGMA page_size").fetchone()[0]

    # Damage only the duplicate key in the unique index, leaving the
    # document used for the state digest intact.
    damaged = bytearray(db.read_bytes())
    offset = damaged.index(b"docXYZ", (page - 1) * size, page * size)
    damaged[offset] = ord("e")
    db.write_bytes(damaged)
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("PRAGMA integrity_check(1)").fetchone() != ("ok",)
        assert conn.execute(
            "SELECT key, text FROM documents NOT INDEXED"
        ).fetchall() == [("docXYZ", "test")]

    with pytest.raises(ValueError):
        if operation == "create":
            Corpus(db, "a", "b", create=True)
        elif operation == "open":
            Corpus(db, "a", "b")
        elif operation == "pinned":
            Corpus(db, "a", "b", expected=pin)
        elif operation == "digest":
            corpus.digest()
        elif operation == "visible":
            corpus.visible("r", 1)
        elif operation == "delete":
            corpus.delete("docXYZ", 2, 1)
        elif operation == "put":
            corpus.put("docXYZ", "new", ("r",), 10, 2, 1)
        else:
            corpus.sweep(5)
    assert db.read_bytes() == damaged
