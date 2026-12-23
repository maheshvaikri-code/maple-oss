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
