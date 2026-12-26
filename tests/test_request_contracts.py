"""One negative corpus against the actual loopback request handlers."""

from __future__ import annotations

import importlib.util
import json
import secrets
import socket
from contextlib import ExitStack
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from typing import Callable
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

import pytest

from maple.autonomy.approval import ApprovalRequest, InMemoryApprovalStore
from maple.autonomy.server import RunServer, WorkflowRegistry
from maple.designer.server import serve

_DECIDE = "/v1/approvals/review/decide"


@pytest.mark.parametrize(
    "service", ["local", "enterprise", "designer", "web", "platform"]
)
def test_request_boundary(service: str, tmp_path: Path) -> None:
    token = secrets.token_hex(32)
    limit = 2048
    calls = Mock(return_value={})
    connect: Callable[[], HTTPConnection]
    with ExitStack() as stack:
        if service == "enterprise":
            pytest.importorskip("jwt")
            from tests.autonomy.test_enterprise_server import DECIDE, Lab

            lab = Lab(tmp_path)
            host = stack.enter_context(lab.server(max_body_bytes=limit))
            lab.port = urlsplit(host.url).port
            token, connect, path = lab.token(), lab.connection, DECIDE
        elif service == "local":
            store = InMemoryApprovalStore()
            store.create(ApprovalRequest("review", "call", "demo", {})).unwrap()
            local = stack.enter_context(
                RunServer(
                    WorkflowRegistry(),
                    auth_token=token,
                    approval_store=store,
                    max_body_bytes=limit,
                )
            )
            port, path = urlsplit(local.url).port, _DECIDE
        else:
            if service == "designer":
                server, tokens = serve(tmp_path / "studio.db")
                stack.enter_context(
                    patch("maple.designer.server.Studio.request", calls)
                )
                token, path, limit = tokens["editor"], "/api", 512 * 1024
            else:
                source = Path(__file__).parents[1] / "apps/maple-web/gateway.py"
                spec = importlib.util.spec_from_file_location(
                    "contract_gateway", source
                )
                assert spec and spec.loader
                gateway = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(gateway)
                limit = 16384
                if service == "web":
                    server = gateway.create_server(token, port=0, dispatch=calls)
                    path = "/api/ask"
                else:
                    sessions = Mock()
                    sessions.authenticate.return_value = calls
                    server = gateway.platform_server(sessions, port=0)
                    path = "/api/v1/session"
            port = server.server_port
            stack.enter_context(server)
            thread = Thread(target=server.serve_forever, args=(0.01,))
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)

        def post(data: bytes, extra: tuple[str, str] | None = None) -> int:
            conn = (
                connect()
                if service == "enterprise"
                else HTTPConnection("127.0.0.1", port, timeout=10)
            )
            try:
                conn.putrequest("POST", path)
                conn.putheader("Authorization", "Bearer " + token)
                conn.putheader("Origin", f"http://127.0.0.1:{conn.port}")
                conn.putheader("Content-Type", "application/json")
                conn.putheader("Content-Length", str(len(data)))
                if extra:
                    conn.putheader(*extra)
                conn.endheaders(data)
                response = conn.getresponse()
                payload = response.read()
                if response.status >= 400:
                    assert (
                        b"private-marker" not in payload
                        and token.encode() not in payload
                    )
                    assert "error" in json.loads(payload)
                return response.status
            finally:
                conn.close()

        valid = (
            b'{"approved":true}'
            if service in ("local", "enterprise")
            else b'{"op":"list"}'
        )
        extra_key = valid[:-1] + b',"private-marker":'
        for bad in (
            b"[]",
            b"null",
            b"{",
            b"\xff",
            valid + b"{}",
            valid[:-1] + b"," + valid[1:],
            extra_key + b'{"a":0,"\\u0061":1}}',
            extra_key + b"NaN}",
            extra_key + b"1e999}",
            extra_key + b'"\\udfff"}',
            extra_key + b'{"\\ud800":1}}',
            extra_key + b"[" * 65 + b"0" + b"]" * 65 + b"}",
        ):
            assert post(bad) == 400, (service, bad[:60])
        for header in (
            ("Content-Encoding", "gzip"),
            ("Content-Length", str(len(valid))),
            ("Content-Type", "text/plain"),
        ):
            expected = (
                415
                if service in ("web", "platform") and header[0] == "Content-Type"
                else 400
            )
            assert post(valid, header) == expected, (service, header)
        if service != "enterprise":
            # A TCP half-close preserves the response channel on plain HTTP.
            partial = HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                partial.request(
                    "POST",
                    path,
                    valid,
                    {
                        "Origin": f"http://127.0.0.1:{port}",
                        "Authorization": "Bearer " + token,
                        "Content-Type": "application/json",
                        "Content-Length": str(len(valid) + 1),
                    },
                )
                assert partial.sock is not None
                partial.sock.shutdown(socket.SHUT_WR)
                assert partial.getresponse().status == 400
            finally:
                partial.close()
        assert post(valid.ljust(limit + 1)) == (400 if service == "designer" else 413)
        if service == "enterprise":
            assert lab.approval().status == "pending"
            assert not lab.logged
        elif service == "local":
            pending = store.get("review").unwrap()
            assert pending and pending.status == "pending"
        else:
            calls.assert_not_called()
        assert post(valid.ljust(limit)) == 200
        if service == "enterprise":
            assert len(lab.logged) == 1
        elif service != "local":
            calls.assert_called_once()


def test_enterprise_field_denials_precede_admission(tmp_path: Path) -> None:
    pytest.importorskip("jwt")
    from tests.autonomy.test_enterprise_server import RESPOND, Lab

    lab = Lab(tmp_path)
    with lab.server() as host:
        lab.port = urlsplit(host.url).port
        token = lab.token()
        assert (
            lab.call(token, RESPOND, {"response": {"confirmed": True}, "extra": 0})
            == 400
        )
        assert lab.call(token, RESPOND, {}) == 400
        assert (
            lab.call(token, "/v1/approvals/remote-approval/decide", {"approved": 1})
            == 400
        )
        assert not lab.logged and not lab.actors
        assert lab.call(token, RESPOND, {"response": {"confirmed": True}}) == 200
        assert len(lab.logged) == 1 and lab.actors == ["reviewer"]


def test_local_body_and_auth_before_dispatch() -> None:
    from maple.autonomy.server import AgentRegistry

    agents = AgentRegistry()
    token = secrets.token_hex(24)
    with RunServer(WorkflowRegistry(), auth_token=token, agent_registry=agents) as host:
        port = urlsplit(host.url).port
        with patch.object(agents, "resume") as resume:
            for data, duplicate in [(b'{"bad":NaN}', False), (b"{}", True)]:
                conn = HTTPConnection("127.0.0.1", port, timeout=5)
                try:
                    conn.putrequest("POST", "/v1/agents/demo/runs/one/resume")
                    conn.putheader("Authorization", "Bearer " + token)
                    if duplicate:
                        conn.putheader("Authorization", "Bearer " + token)
                    conn.putheader("Content-Type", "application/json")
                    conn.putheader("Content-Length", str(len(data)))
                    conn.endheaders(data)
                    assert conn.getresponse().status == (401 if duplicate else 400)
                finally:
                    conn.close()
            resume.assert_not_called()


@pytest.mark.parametrize("size", [None, "0"])
def test_bodyless_commands_still_validate_headers(size: str | None) -> None:
    from maple.autonomy.server import AgentRegistry

    agents = AgentRegistry()
    token = secrets.token_hex(24)
    with RunServer(WorkflowRegistry(), auth_token=token, agent_registry=agents) as host:
        port = urlsplit(host.url).port
        for action in ("resume", "cancel"):
            with patch.object(agents, action, wraps=getattr(agents, action)) as invoke:
                for media in [
                    ("application/json", "text/plain"),
                    (),
                    ("application/json",),
                ]:
                    conn = HTTPConnection("127.0.0.1", port, timeout=5)
                    try:
                        conn.putrequest("POST", f"/v1/agents/demo/runs/one/{action}")
                        conn.putheader("Authorization", "Bearer " + token)
                        if size is not None:
                            conn.putheader("Content-Length", size)
                        for value in media:
                            conn.putheader("Content-Type", value)
                        conn.endheaders()
                        response = conn.getresponse()
                        response.read()
                        if len(media) == 2:
                            assert response.status == 400
                            invoke.assert_not_called()
                    finally:
                        conn.close()
                assert invoke.call_count == 2


def test_invalid_framing_does_not_wait_for_an_unsent_body() -> None:
    token = secrets.token_hex(24)
    with RunServer(
        WorkflowRegistry(), auth_token=token, approval_store=InMemoryApprovalStore()
    ) as host:
        conn = HTTPConnection("127.0.0.1", urlsplit(host.url).port, timeout=3)
        try:
            conn.putrequest("POST", _DECIDE)
            conn.putheader("Authorization", "Bearer " + token)
            conn.putheader("Content-Type", "text/plain")
            conn.putheader("Content-Length", "17")
            conn.endheaders()
            assert conn.getresponse().status == 400
        finally:
            conn.close()
