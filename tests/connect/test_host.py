import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

import pytest

from maple.connect import (
    ConnectError,
    EnvironmentSecrets,
    Gateway,
    Operation,
    SQLiteAudit,
)


def test_scoped_rotation_and_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "events.db"
    resolve = EnvironmentSecrets({("alpha", "service"): "CONNECT_TEST_VALUE"})
    handler = Mock(return_value={"answer": "ok"})
    op = Operation("remote.read", "Read", ("query",), handler, credential="service")
    gateway = Gateway(
        [op],
        [(tenant, "agent", op.name) for tenant in ("alpha", "beta")],
        audit=SQLiteAudit(path),
        approve=lambda *_: True,
        resolve=resolve,
    )
    args = {"query": "sensitive-payload"}
    registry = gateway.registry("alpha", "agent")
    for value in ("first-value", "second-value"):
        monkeypatch.setenv("CONNECT_TEST_VALUE", value)
        assert registry.execute(op.name, args).unwrap() == {"answer": "ok"}
        handler.assert_called_with(args, value)
    with pytest.raises(ConnectError, match="failed"):
        gateway.call("beta", "agent", op.name, args)
    assert handler.call_count == 2
    audit = SQLiteAudit(path)
    assert [e["event"] for e in audit.recent("beta")] == ["failed", "start"]
    assert len(audit.recent("alpha")) == 4
    assert all(
        x not in path.read_bytes()
        for x in (b"first-value", b"second-value", b"sensitive-payload", b"answer")
    )
    if os.name == "posix":
        assert path.stat().st_mode & 0o077 == 0


def test_concurrent_audit_and_lost_sink(tmp_path: Path) -> None:
    path = tmp_path / "events.db"
    audit = SQLiteAudit(path)
    handler = Mock(return_value=True)
    op = Operation("local.read", "Test", (), handler, approval=False)
    grant = ("alpha", "agent", op.name)
    gateway = Gateway([op], [grant], audit=audit)
    with ThreadPoolExecutor(max_workers=6) as pool:
        assert all(pool.map(lambda _: gateway.call(*grant, {}), range(36)))
    events = audit.recent("alpha", 100)
    ids = {e["request_id"] for e in events}
    assert len(ids) == 36
    for key in ids:
        assert [e["event"] for e in events if e["request_id"] == key] == [
            "success",
            "start",
        ]
    path.rename(tmp_path / "saved.db")
    with pytest.raises(ConnectError, match="audit_unavailable"):
        gateway.call(*grant, {})
    assert handler.call_count == 36 and not path.exists()


def test_journal_boundaries(tmp_path: Path) -> None:
    path = tmp_path / "events.db"
    audit = SQLiteAudit(path)
    alias = tmp_path / "alias"
    alias.symlink_to(path)
    with pytest.raises(ConnectError):
        SQLiteAudit(alias)
    with pytest.raises(ConnectError):
        audit.recent("demo", 501)
    with pytest.raises(ConnectError):
        EnvironmentSecrets({("demo", "alias"): "bad=name"})
    audit("demo", "a", "a.b", "start", "r")
    with pytest.raises(ConnectError):
        audit("other", "a", "a.b", "success", "r")
    audit("demo", "a", "a.b", "success", "r")
    with pytest.raises(sqlite3.IntegrityError):
        audit("demo", "a", "a.b", "failed", "r")


def test_schema_identity_and_version(tmp_path: Path) -> None:
    from contextlib import closing

    path = tmp_path / "journal"
    audit = SQLiteAudit(path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
        db.execute("PRAGMA user_version=2")
    with pytest.raises(ConnectError):
        SQLiteAudit(path)
    with pytest.raises(ConnectError):
        audit.recent("demo")
    foreign = tmp_path / "other"
    foreign.touch(mode=0o600)
    with closing(sqlite3.connect(foreign)) as db:
        db.execute("CREATE TABLE other(id INTEGER)")
    with pytest.raises(ConnectError):
        SQLiteAudit(foreign)
    with closing(sqlite3.connect(foreign)) as db:
        assert db.execute("SELECT name FROM sqlite_master").fetchall() == [("other",)]


def test_empty_foreign_database_is_not_claimed(tmp_path: Path) -> None:
    from contextlib import closing

    path = tmp_path / "foreign"
    path.touch(mode=0o600)
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA application_id=123")
    with pytest.raises(ConnectError, match="audit_unavailable"):
        SQLiteAudit(path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA application_id").fetchone() == (123,)
        assert db.execute("PRAGMA user_version").fetchone() == (0,)
        assert db.execute("SELECT name FROM sqlite_master").fetchall() == []
