"""Check bootstrap integrity on real dedicated SQLite files."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from maple.communication._resume import Inbox, Route
from maple.connect.contract import ConnectError
from maple.connect.control_store import SQLiteControlStore
from maple.connect.host import SQLiteAudit
from maple.connect.journal import OperationsJournal
from maple.designer.studio import Studio
from maple.monitoring.distributed import EvaluationLedger
from maple.observe.ledger import Ledger
from maple.operations.quota import Quota, QuotaError
from maple.state.store import StateStore, StorageBackend

STORES = {
    "state_entries": lambda p: StateStore(
        StorageBackend.DATABASE, config={"database_path": str(p)}
    ),
    "versions": Studio,
    "progress": lambda p: Inbox(p, Route("a", "b", "c", "d")),
    "producers": lambda p: EvaluationLedger(p, ("sender",)),
    "maple_connect_controls": lambda p: SQLiteControlStore(p).initialize(),
    "maple_connect_journal": lambda p: OperationsJournal(
        SQLiteControlStore(p)
    ).initialize(),
    "connect_events": SQLiteAudit,
    "usage": lambda p: Quota(p, {"actor": 1}),
}
if os.name == "posix":
    STORES["events"] = lambda p: Ledger(p, "tenant")


@pytest.mark.parametrize("table", list(STORES))
@pytest.mark.parametrize("fault", ["future", "partial", "foreign"])
def test_invalid_store_unchanged(tmp_path: Path, table: str, fault: str) -> None:
    tmp_path.chmod(0o700)
    path = tmp_path / "store.db"
    create = STORES[table]
    create(path)
    create(path)
    with closing(sqlite3.connect(path)) as db, db:
        if fault == "future":
            db.execute("PRAGMA user_version=999")
        elif fault == "foreign":
            db.execute("PRAGMA application_id=123")
        else:
            db.execute(f"ALTER TABLE {table} RENAME TO unexpected")
        before = list(db.iterdump())
    with pytest.raises((ValueError, ConnectError, QuotaError, sqlite3.DatabaseError)):
        create(path)
    with closing(sqlite3.connect(path)) as db:
        assert list(db.iterdump()) == before
        if fault == "future":
            assert db.execute("PRAGMA user_version").fetchone() == (999,)


def test_connect_companions(tmp_path: Path) -> None:
    store = SQLiteControlStore(tmp_path / "control.db")
    journal = OperationsJournal(store)
    for _ in range(2):
        store.initialize()
        journal.initialize()


def test_connect_rejects_corrupt_companion(tmp_path: Path) -> None:
    path = tmp_path / "control.db"
    store = SQLiteControlStore(path)
    OperationsJournal(store).initialize()
    with closing(sqlite3.connect(path)) as db:
        db.execute("ALTER TABLE maple_connect_journal ADD extra INTEGER")
    with pytest.raises(ConnectError):
        store.initialize()
    with closing(sqlite3.connect(path)) as db:
        assert not db.execute(
            "SELECT name FROM sqlite_master WHERE name='maple_connect_controls'"
        ).fetchall()
