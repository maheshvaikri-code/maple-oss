"""Exercise wire boundaries without requiring a live cluster by default."""

import json
import os
import socket
from concurrent.futures import ThreadPoolExecutor

import pytest

from tools import durable_wire_cut_drill as drill


def _frame(tag: bytes, body: bytes) -> bytes:
    return tag + (4 + len(body)).to_bytes(4, "big") + body


_RECEIPT = {"run_id": "example", "version": "1", "accepted_at": "time"}
_JSON = json.dumps(_RECEIPT).encode()
_ROW = _frame(b"D", b"\x00\x01" + len(_JSON).to_bytes(4, "big") + _JSON)
_ACTIVE = _frame(b"Z", b"T")
_COMMIT = _frame(b"C", b"COMMIT\0")


@pytest.mark.parametrize("after_commit", [False, True])
def test_cut_withholds_only_target_frame(after_commit: bool) -> None:
    client, front = socket.socketpair()
    back, server = socket.socketpair()
    with client, front, back, server, ThreadPoolExecutor(1) as pool:
        client.settimeout(2)
        server.settimeout(2)
        relay = pool.submit(drill._relay, front, back, after_commit)
        client.sendall(b"query")
        with server.makefile("rb") as request:
            assert request.read(5) == b"query"
        prefix = _frame(b"N", _COMMIT) + _ROW + _frame(b"C", b"SELECT 1\0")
        server.sendall(prefix + _ACTIVE + _COMMIT)
        assert relay.result(timeout=2) == _RECEIPT
        front.close()
        with client.makefile("rb") as stream:
            assert stream.read() == prefix + (_ACTIVE if after_commit else b"")


@pytest.mark.parametrize(
    "response",
    [
        b"C\x00",
        b"D\xff\xff\xff\xff",
        _COMMIT,
        _ROW + _COMMIT,
        _ROW + _ROW + _ACTIVE + _COMMIT,
        _frame(b"D", b"\x00\x01\x00\x00\x00\x02{}") + _ACTIVE + _COMMIT,
        _frame(b"D", b"\x00\x01\x00\x00\x00\x03{}") + _ACTIVE + _COMMIT,
    ],
)
def test_missing_transaction_evidence_fails_closed(response: bytes) -> None:
    client, front = socket.socketpair()
    back, server = socket.socketpair()
    with client, front, back, server:
        server.sendall(response)
        server.shutdown(socket.SHUT_WR)
        with pytest.raises(RuntimeError):
            drill._relay(front, back, True)


@pytest.mark.skipif(
    os.getenv("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="opt in to a disposable PostgreSQL 17 cluster",
)
def test_live_wire_cuts(capsys: pytest.CaptureFixture[str]) -> None:
    drill.main()
    assert capsys.readouterr().out.splitlines()[1:] == [
        "pre-commit cut: DATABASE_ERROR, no runs, tasks or events",
        "lost COMMIT reply: DATABASE_ERROR, original receipt recovered",
        "same key: unchanged history, conflict refused, one verified result",
        "server stopped",
    ]
