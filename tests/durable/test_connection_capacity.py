"""Session ownership, bounded admission and disposal after uncertain work."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event, get_ident
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from maple.durable import Database, DurableError, Registry, _connections
from maple.durable._connections import _pooled


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[MagicMock]:
    pytest.importorskip("pg8000")
    sessions: list[MagicMock] = []

    def connect(db: Database) -> MagicMock:
        conn = MagicMock()
        conn.config = db.user, db.database
        conn.owner = get_ident()
        conn.notices = []
        conn.close.side_effect = lambda: setattr(conn, "closed_by", get_ident())
        sessions.append(conn)
        return conn

    monkeypatch.setattr(Database, "connect", connect)
    return sessions


@pytest.mark.parametrize("limit", [0, 33, True, 1.5])
def test_invalid_limit(limit: int) -> None:
    with pytest.raises(DurableError, match="INVALID_POOL"):
        with _pooled(Database("a", "lab"), limit):
            pytest.fail("invalid limit admitted")


def test_scope_and_authority(opened: list[MagicMock]) -> None:
    db = Database("a", "lab")
    db.call("renew_agent")
    db.call("renew_agent")
    with _pooled(db, 1) as first:
        first.call("renew_agent")
        first.call("renew_agent")
        with _pooled(db, 1) as other:
            other.call("renew_agent")
        for config in (replace(db, user="b"), replace(db, database="test")):
            with _pooled(config, 1) as isolated:
                isolated.call("renew_agent")
        first.call("renew_agent")
        with pytest.raises(DurableError, match="POOL_CLOSED"):
            replace(first, user="b").call("renew_agent")
        with first._transaction():
            pass
        assert not opened[2].close.called
    assert [c.config for c in opened] == [
        ("a", "lab"),
        ("a", "lab"),
        ("a", "lab"),
        ("a", "lab"),
        ("b", "lab"),
        ("a", "test"),
        ("a", "lab"),
    ]
    assert opened[2].commit.call_count == 3
    for conn in opened:
        conn.close.assert_called_once()
        assert conn.closed_by == conn.owner
    with pytest.raises(DurableError, match="POOL_CLOSED"):
        first.call("renew_agent")


@pytest.mark.parametrize(
    "failure", ["warning", "warning_close", "commit", "reset", "execute"]
)
def test_failure_never_reuses_or_replays(opened: list[MagicMock], failure: str) -> None:
    with _pooled(Database("a", "lab"), 1) as db:
        db.call("renew_agent")
        conn = opened[0]
        code = "DATABASE_ERROR"
        if failure.startswith("warning"):
            if failure == "warning_close":
                conn.close.side_effect = OSError("private detail")
            code = "COMMIT_UNCONFIRMED"
            conn.commit.side_effect = lambda: conn.notices.append({b"V": b"WARNING"})
        elif failure == "commit":
            conn.commit.side_effect = OSError("private detail")
        else:
            conn.cursor.return_value.execute.side_effect = (
                [None, OSError()] if failure == "reset" else OSError()
            )
        with pytest.raises(DurableError, match=f"^{code}$"):
            db.call("finish_task")
        assert len(opened) == 1
        assert conn.commit.call_count == (1 if failure == "execute" else 2)
        conn.close.assert_called_once()
        db.call("renew_agent")
        assert len(opened) == 2
    opened[1].close.assert_called_once()


def test_bound_and_drain(
    opened: list[MagicMock], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_connections, "_WAIT_SECONDS", 0.01)
    entered, release = Event(), Event()

    def block() -> None:
        entered.set()
        assert release.wait(3)

    with pytest.raises(ValueError, match="scope failure"):
        with _pooled(Database("a", "lab"), 1) as db:
            db.call("renew_agent")
            opened[0].commit.side_effect = block
            with ThreadPoolExecutor(1) as workers:
                future = workers.submit(db.call, "renew_task")
                try:
                    assert entered.wait(3)
                    with pytest.raises(DurableError, match="POOL_TIMEOUT"):
                        db.call("claim_task")
                    assert len(opened) == 1
                finally:
                    release.set()
                future.result(timeout=3)
            raise ValueError("scope failure")
    opened[0].close.assert_called_once()


@pytest.mark.durable
def test_worker_session_reuse(
    durable_db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = "session-" + uuid4().hex
    worker = replace(durable_db, user="maple_test_worker")
    durable_db.grant(worker.user, ws, "worker", "echo@1")
    connect = Database.connect
    opened = []

    def count(db: Database) -> object:
        conn = connect(db)
        opened.append(conn)
        return conn

    monkeypatch.setattr(Database, "connect", count)
    with _pooled(worker, 1) as db:
        registry = Registry(db, ws)
        token = registry.register("agent", ["echo@1"])
        registry.renew("agent", token)
        registry.withdraw("agent", token)
        assert len(opened) == 1
        with pytest.raises(DurableError, match="STALE_AGENT"):
            registry.renew("agent", token)
        token = registry.register("replacement", ["echo@1"])
        registry.withdraw("replacement", token)
        assert len(opened) == 2


@pytest.mark.durable
def test_reset_restores_session_defaults(durable_db: Database) -> None:
    session = _connections._Session(
        **vars(replace(durable_db, user="maple_test_worker"))
    )
    try:
        with session._transaction() as cur:
            cur.execute("SELECT pg_backend_pid()")
            pid = cur.fetchone()[0]
            cur.execute("SET application_name='dirty'")
            cur.execute("SET synchronous_commit=off")
        with session._transaction() as cur:
            cur.execute(
                "SELECT pg_backend_pid(), current_setting('application_name'), "
                "current_setting('synchronous_commit'), "
                "current_setting('statement_timeout'), "
                "current_setting('lock_timeout')"
            )
            assert tuple(cur.fetchone()) == (pid, "maple-durable", "on", "8s", "3s")
    finally:
        session.close()


def test_cleanup_preserves_uncertain_outcome(opened: list[MagicMock]) -> None:
    entered, release = Event(), Event()

    def block() -> None:
        entered.set()
        assert release.wait(3)

    with pytest.raises(DurableError, match="^COMMIT_UNCONFIRMED$"):
        with _pooled(Database("a", "lab"), 2) as db:
            db.call("renew_agent")
            opened[0].commit.side_effect = block
            with ThreadPoolExecutor(1) as workers:
                future = workers.submit(db.call, "renew_task")
                try:
                    assert entered.wait(3)
                    db.call("claim_task")
                    opened[1].close.side_effect = OSError("private detail")
                finally:
                    release.set()
                future.result(timeout=3)
            raise DurableError("COMMIT_UNCONFIRMED")
    for conn in opened:
        conn.close.assert_called_once()
