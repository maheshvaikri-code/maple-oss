"""Privileges and connection policy must survive direct database calls."""

import socket
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError


def test_connection_requires_exactly_one_endpoint():
    pytest.importorskip("pg8000")
    for host, sock in [(None, None), ("remote", "/tmp/db")]:
        with pytest.raises(DurableError, match="INVALID_DATABASE_CONFIG"):
            Database("tester", "test", host=host, unix_sock=sock).connect()


def test_database_identity_does_not_expose_password():
    assert "sentinel" not in repr(Database("tester", "test", password="sentinel"))


@pytest.mark.durable
def test_refuse_plaintext_server(durable_db):
    def refuse_tls():
        conn, _ = server.accept()
        with conn:
            conn.settimeout(3)
            request = conn.recv(8)
            conn.sendall(b"N")
            return request, conn.recv(1)

    with socket.socket() as server, ThreadPoolExecutor(1) as pool:
        server.settimeout(5)
        server.bind(("127.0.0.1", 0))
        server.listen()
        refusal = pool.submit(refuse_tls)
        tcp = Database("tester", "lab", host="127.0.0.1", port=server.getsockname()[1])
        with pytest.raises(DurableError, match="DATABASE_UNAVAILABLE"):
            tcp.connect()
        request, rest = refusal.result(timeout=5)
        assert len(request) == 8 and rest == b""


@pytest.mark.durable
def test_login_cannot_escalate(durable_db):
    ws = "w" + uuid4().hex
    client = replace(durable_db, user="maple_test_client")
    durable_db.grant(client.user, ws, "submitter")
    assert client.call("check_runtime") == {"version": 1}
    with pytest.raises(DurableError, match="FORBIDDEN"):
        client.grant(client.user, ws, "operator")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        client.call("register_agent", ws, "intruder", '["echo@1"]', 15)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        with client._transaction() as cur:
            cur.execute("SELECT * FROM maple_v1.agents")
    with pytest.raises(DurableError, match="INVALID_OPERATION"):
        client.call("invalid; select session_user")


@pytest.mark.durable
def test_unprotected_unix_socket_is_refused(tmp_path, durable_db):
    public = tmp_path / "shared"
    public.mkdir()
    public.chmod(0o777)
    for sock in ("relative", str(public / "socket")):
        with pytest.raises(DurableError, match="UNSAFE_SOCKET"):
            replace(durable_db, unix_sock=sock).connect()


@pytest.mark.durable
def test_expiry_during_row_lock_is_checked_at_dispatch(durable_db):
    from maple.durable.client import DurableClient
    from maple.durable.registry import Registry

    db = durable_db
    ws = "w" + uuid4().hex
    plan = [[{"name": "echo", "policy": "pure"}]]
    db.grant(db.user, ws, "worker", "echo@1")
    db.grant(db.user, ws, "submitter")
    db.define(ws, "echo", "1", plan)
    client = DurableClient(db, ws)
    run = client.submit("key", "echo", "1", {}, plan)
    token = Registry(db, ws).register("w", ["echo@1"], ttl=1)
    with ThreadPoolExecutor(1) as pool:
        with db._transaction() as cur:
            cur.execute(
                "SELECT 1 FROM maple_v1.agents WHERE workspace=%s FOR UPDATE", (ws,)
            )
            claim = pool.submit(
                db.call, "claim_task", ws, "w", token, "echo@1", 10, '["echo"]'
            )
            cur.execute("SELECT pg_sleep(1.1)")
        with pytest.raises(DurableError, match="STALE_AGENT"):
            claim.result(timeout=5)
    assert client.status(run["run_id"])["state"] == "queued"


@pytest.mark.durable
@pytest.mark.parametrize(
    "raw",
    [
        "[" + ",".join(["1e308"] * 250) + "]",
        "[" * 34 + "1" + "]" * 34,
        "9" * 4500,
        "1e400",
    ],
)
def test_authority_bounds_normalized_json(durable_db, raw):
    db = durable_db
    ws = "w" + uuid4().hex
    db.grant(db.user, ws, "submitter")
    db.define(ws, "echo", "1", [[{"name": "echo", "policy": "pure"}]])
    with pytest.raises(DurableError, match="INVALID_JSON"):
        db.call(
            "submit_run",
            ws,
            "key",
            "echo",
            "1",
            raw,
            '[[{"name":"echo","policy":"pure"}]]',
        )
    with db._transaction() as cur:
        cur.execute("SELECT count(*) FROM maple_v1.runs WHERE workspace=%s", (ws,))
        assert cur.fetchone()[0] == 0


@pytest.mark.durable
def test_lost_socket_does_not_expose_driver_error(durable_db):
    with pytest.raises(DurableError, match="DATABASE_ERROR"):
        with durable_db._transaction() as cur:
            cur.execute("SELECT 1")
            cur._c._usock.shutdown(socket.SHUT_RDWR)
            cur.execute("SELECT 1")


@pytest.mark.parametrize(
    "notice",
    [
        {b"V": b"WARNING", b"M": b"private provider detail"},
        {b"S": b"WARNING"},
        {b"C": b"01000", b"S": b"AVERTISSEMENT"},
    ],
)
def test_commit_warning_prevents_success(monkeypatch, notice):
    pytest.importorskip("pg8000")
    from unittest.mock import MagicMock

    conn = MagicMock()
    conn.notices = []
    conn.commit.side_effect = lambda: conn.notices.append(notice)
    monkeypatch.setattr(Database, "connect", lambda self: conn)
    with pytest.raises(DurableError, match="^COMMIT_UNCONFIRMED$"):
        Database("sender", "lab").call("check_runtime")
    conn.close.assert_called_once()


def test_prior_notices_do_not_mask_success(monkeypatch):
    pytest.importorskip("pg8000")
    from unittest.mock import MagicMock

    conn = MagicMock()
    conn.notices = [{b"V": b"WARNING"}]
    conn.commit.side_effect = lambda: conn.notices.append({b"V": b"NOTICE"})
    monkeypatch.setattr(Database, "connect", lambda self: conn)
    with Database("sender", "lab")._transaction():
        pass
    conn.commit.assert_called_once()


def test_legacy_replay_requires_schema_update(monkeypatch):
    pytest.importorskip("pg8000")
    from unittest.mock import MagicMock

    conn = MagicMock()
    cur = conn.cursor.return_value
    cur.fetchone.return_value = (False,)
    monkeypatch.setattr(Database, "connect", lambda self: conn)
    with pytest.raises(DurableError, match="^SCHEMA_UPGRADE_REQUIRED$"):
        Database("sender", "lab").call(
            "submit_run", "lab", "old", "echo", "1", "{}", "[]"
        )
    cur.execute.assert_called_once()
    conn.commit.assert_not_called()


@pytest.mark.durable
def test_replay_marker_must_be_on_current_submit_function(durable_db, monkeypatch):
    from contextlib import nullcontext

    # Reproduce the function metadata left by pre-fix SQL. Roll back the
    # entire fixture so this does not modify the authority for other tests.
    with pytest.raises(DurableError, match="^SCHEMA_UPGRADE_REQUIRED$"):
        with durable_db._transaction() as cur:
            cur.execute(
                "ALTER FUNCTION maple_v1.submit_run(text,text,text,text,text,text) "
                "RESET maple.replay_barrier"
            )
            cur.execute("SET LOCAL maple.replay_barrier='1'")
            monkeypatch.setattr(Database, "_transaction", lambda self: nullcontext(cur))
            durable_db.call("submit_run", "lab", "k", "echo", "1", "{}", "[]")
