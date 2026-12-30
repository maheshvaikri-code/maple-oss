"""Verify the private Studio transport without a live authority."""

from __future__ import annotations

import http.client
import json
from pathlib import Path
from threading import Thread
from typing import Iterator, cast
from unittest.mock import Mock

import pytest

from tools.management_studio import StudioServer, main


@pytest.fixture
def server() -> Iterator[StudioServer]:
    data = Mock(role="author")
    data.snapshot.return_value = {"version": 1}
    with StudioServer(data) as host:
        thread = Thread(target=host.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        try:
            yield host
        finally:
            host.shutdown()
            thread.join(3)
            assert not thread.is_alive()


def request(
    host: StudioServer, path: str, body: bytes = b"{}", **headers: str
) -> tuple[int, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", host.server_port, timeout=3)
    fields = {
        "Origin": host.origin,
        "Content-Type": "application/json",
        "Authorization": "Bearer " + host.token,
        **headers,
    }
    try:
        connection.request("POST", path, body, fields)
        response = connection.getresponse()
        assert response.getheader("Cache-Control") == "no-store"
        data = response.read()
        assert host.token.encode() not in data
        return response.status, data
    finally:
        connection.close()


def test_studio_rejects_cross_origin_and_invalid_authorization(
    server: StudioServer,
) -> None:
    for fields in (
        {"Origin": "null"},
        {"Origin": ""},
        {"Host": "other.test"},
        {"Authorization": ""},
        {"Authorization": "Bearer wrong"},
    ):
        assert request(server, "/api/snapshot", b"{}", **fields)[0] == 403
    assert not cast(Mock, server.data).mock_calls
    assert request(server, "/api/snapshot") == (200, b'{"version": 1}')


def test_studio_invalid_actions_have_no_effect(server: StudioServer) -> None:
    for path, body in (
        ("snapshot", b'{"other":1}'),
        ("inspect", b'{"change":"a","change":"b"}'),
        ("decide", b'{"approve":1,"change":"a","confirmation":"pin"}'),
        ("propose", b"[]"),
        (
            "decide",
            b'{"approve":true,"change":"a","confirmation":"pin","role":"reviewer"}',
        ),
    ):
        assert request(server, "/api/" + path, body)[0] == 400
    assert (
        request(server, "/api/propose", b"{}", **{"Content-Type": "text/plain"})[0]
        == 400
    )
    assert not cast(Mock, server.data).mock_calls


def test_studio_assets_and_errors_never_expose_credentials(
    server: StudioServer,
) -> None:
    for path, expected in (
        ("/", 200),
        ("/studio.js", 200),
        ("/capabilities.js", 200),
        ("/studio.css", 200),
        ("/../management_studio.py", 404),
        ("/api/snapshot", 404),
    ):
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        conn.request("GET", path)
        reply = conn.getresponse()
        assert reply.status == expected
        assert "frame-ancestors 'none'" in str(
            reply.getheader("Content-Security-Policy")
        )
        assert server.token.encode() not in reply.read()
        conn.close()
    cast(Mock, server.data).snapshot.side_effect = RuntimeError("private credentials")
    status, body = request(server, "/api/snapshot")
    assert status == 503 and b"private" not in body


def test_studio_forwards_exact_decision(server: StudioServer) -> None:
    cast(Mock, server.data).role = "reviewer"
    body = json.dumps(dict(change="change", approve=False, confirmation="pin")).encode()
    assert request(server, "/api/decide", body)[0] == 200
    cast(Mock, server.data).decide.assert_called_once_with(
        "change", approve=False, confirmation="pin"
    )


def test_studio_refuses_lossy_policy_numbers(server: StudioServer) -> None:
    source = cast(Mock, server.data)
    policy = {"grants": [{"expires_at": 2**53 + 1}]}
    source.snapshot.return_value = policy
    assert request(server, "/api/snapshot") == (422, b"{}")
    source.role = "reviewer"
    source.inspect.return_value = {"proposed": policy, "confirmation": "pin"}
    body = b'{"change":"proposal"}'
    assert request(server, "/api/inspect", body) == (422, b"{}")
    policy["grants"][0]["expires_at"] = 2**53 - 1
    assert request(server, "/api/inspect", body)[0] == 200


def test_operations_route_scoped_to_authenticated_operator(
    server: StudioServer,
) -> None:
    source = cast(Mock, server.data)
    source.operations.return_value = {"sources": [], "observe": None}
    for fields in ({"Origin": "null"}, {"Authorization": "Bearer invalid"}):
        assert request(server, "/api/operations", b"{}", **fields)[0] == 403
    assert request(server, "/api/operations", b'{"workspace":"other"}')[0] == 400
    source.operations.assert_not_called()
    status, raw = request(server, "/api/operations")
    assert status == 200 and json.loads(raw) == source.operations.return_value
    source.operations.assert_called_once_with()
    source.operations.side_effect = RuntimeError("private-flow-data")
    assert request(server, "/api/operations") == (503, b"{}")


@pytest.mark.parametrize(
    "case", ["missing", "unconfirmed", "wrong", "enrollment", "orphan"]
)
def test_observe_configuration(
    case: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ledger = tmp_path / "observe.db"
    if case != "missing":
        ledger.touch()
    args = ["studio", "--role", "author", "--workspace", "north", "--tenant", "example"]
    if case != "orphan":
        args.extend(["--observe-ledger", str(ledger)])
    if case != "unconfirmed":
        args.extend(["--observe-workspace", "south" if case == "wrong" else "north"])
    if case == "enrollment":
        args.extend(["--enroll-local", "identity", "--username", "operator"])
    monkeypatch.setattr("sys.argv", args)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "matching --observe-workspace" in capsys.readouterr().err


def test_lab_connect_requires_binding_opt_in_and_current_authority(
    server: StudioServer,
) -> None:
    from maple.durable import DurableError
    from tools._studio_data import StudioData

    source = Mock(spec=StudioData, role="author", _distributed=Mock())
    server.data = source
    path = "/api/lab-connect"
    assert request(server, path) == (403, b"{}")
    source.lab_connect_change = Mock()
    source._changes.return_value.current.side_effect = DurableError("FORBIDDEN")
    assert request(server, path) == (403, b"{}")
    source._changes.return_value.current.assert_called_once_with()
    source.lab_connect_change.assert_not_called()


@pytest.mark.parametrize("profile", ["studio", "workspace"])
def test_numeric_loopback_startup_without_dns(profile: str) -> None:
    from unittest.mock import patch

    from tools.workspace import Server

    with patch("socket.getfqdn", side_effect=AssertionError("unexpected DNS lookup")):
        with (
            StudioServer(Mock(role="author")) if profile == "studio" else Server()
        ) as listener:
            assert listener.server_name == "127.0.0.1"
            assert listener.server_port > 0
            assert listener.socket.getsockname() == ("127.0.0.1", listener.server_port)


def test_private_listener_refuses_non_loopback_before_bind() -> None:
    from http.server import BaseHTTPRequestHandler
    from unittest.mock import patch

    from tools._loopback_http import LoopbackHTTPServer

    with patch("socketserver.TCPServer.server_bind") as bind:
        with pytest.raises(ValueError, match="loopback"):
            LoopbackHTTPServer(("192.0.2.1", 0), BaseHTTPRequestHandler)
        bind.assert_not_called()
