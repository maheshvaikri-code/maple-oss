# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Socket-level RunServer resilience checks."""

import socket
import threading
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.request import urlopen

import pytest

from maple.autonomy import EventStream
from maple.autonomy.server import (
    RunClient,
    RunServer,
    WorkflowRegistry,
    _MAPLEHTTPServer,
    _RequestHandler,
)


def connect(host: RunServer) -> socket.socket:
    port = urlsplit(host.url).port
    assert port
    return socket.create_connection(("127.0.0.1", port), timeout=2)


def disconnected(peer: socket.socket) -> None:
    try:
        assert peer.recv(1) == b""
    except ConnectionResetError:
        pass


def idle(host: RunServer) -> None:
    listener = host._server or host._retired
    if listener:
        with listener._condition:
            assert listener._condition.wait_for(lambda: not listener.busy(), 2)


def test_overload_and_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_MAPLEHTTPServer, "worker_limit", 1)
    with RunServer(WorkflowRegistry()) as host, connect(host) as stalled:
        stalled.sendall(b"GET /healthz HTTP/1.1\r\n")
        with connect(host) as excess:
            disconnected(excess)
        assert host._server and host._server.busy()
        stalled.shutdown(socket.SHUT_RDWR)
        idle(host)
        with urlopen(host.url + "/healthz", timeout=2) as response:
            assert response.status == 200


def test_worker_start_failure_releases_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_: Any) -> None:
        raise RuntimeError("no workers")

    with RunServer(WorkflowRegistry()) as host:
        with monkeypatch.context() as patch:
            patch.setattr(threading.Thread, "start", fail)
            with connect(host) as peer:
                disconnected(peer)
        idle(host)
        with urlopen(host.url + "/healthz", timeout=2) as response:
            assert response.status == 200


def test_deadline_interrupts_partial_body(monkeypatch: pytest.MonkeyPatch) -> None:
    _assert_partial_body_deadline(monkeypatch)


def test_deadline_when_shutdown_only_interrupts_writer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A duplicate socket's shutdown may not wake the reader on Windows.
    shutdown = socket.socket.shutdown

    def shutdown_writer(sock: socket.socket, how: int) -> None:
        shutdown(sock, socket.SHUT_WR if how == socket.SHUT_RDWR else how)

    monkeypatch.setattr(socket.socket, "shutdown", shutdown_writer)
    _assert_partial_body_deadline(monkeypatch)


def _assert_partial_body_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_MAPLEHTTPServer, "ingress_seconds", 0.2)
    stream = EventStream()
    reading = threading.Event()
    read = _RequestHandler._read_body_bytes

    def read_slowly(handler: _RequestHandler) -> bytes:
        # A longer idle timeout isolates the absolute ingress deadline.
        handler.connection.settimeout(5)
        reading.set()
        return read(handler)

    monkeypatch.setattr(_RequestHandler, "_read_body_bytes", read_slowly)
    with RunServer(
        WorkflowRegistry(), event_stream=stream, auth_token="event-token"
    ) as host, connect(host) as peer:
        peer.sendall(
            b"POST /v1/events HTTP/1.1\r\nContent-Type: application/json\r\n"
            b"Authorization: Bearer event-token\r\n"
            b"Content-Length: 120\r\n\r\n{"
        )
        assert reading.wait(1)
        disconnected(peer)
        idle(host)
        assert not stream.snapshot().unwrap()


def test_stalled_tls_recovers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.autonomy.test_enterprise_server import Lab

    lab = Lab(tmp_path)
    monkeypatch.setattr(_MAPLEHTTPServer, "ingress_seconds", 0.5)
    with lab.server() as host:
        lab.port = urlsplit(host.url).port
        with connect(host) as stalled:
            disconnected(stalled)
        idle(host)
        assert lab.call(lab.token()) == 200


def test_shutdown_blocks_restart_until_callback_returns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered, release = threading.Event(), threading.Event()
    original = _RequestHandler._write_json

    def wait(handler: Any, *args: Any, **kwargs: Any) -> None:
        entered.set()
        assert release.wait(5)
        original(handler, *args, **kwargs)

    monkeypatch.setattr(_RequestHandler, "_write_json", wait)
    monkeypatch.setattr(_MAPLEHTTPServer, "grace_seconds", 0.05)
    with RunServer(WorkflowRegistry()) as host, connect(host) as peer:
        peer.sendall(b"GET /healthz HTTP/1.1\r\n\r\n")
        try:
            assert entered.wait(2)
            host.close()
            disconnected(peer)
            with pytest.raises(RuntimeError, match="draining"):
                host.start()
        finally:
            release.set()
        idle(host)
        host.start()


def test_invalid_timeout() -> None:
    for value in (float("nan"), float("inf"), 1e100):
        with pytest.raises(ValueError, match="timeout"):
            RunClient("http://127.0.0.1", timeout_seconds=value)
