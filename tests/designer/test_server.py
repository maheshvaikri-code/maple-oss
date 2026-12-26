# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# MAPLE - Multi Agent Protocol Language Engine.
# Created by: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri).
"""HTTP boundary checks using real loopback sockets."""

from __future__ import annotations

import json
import sys
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from typing import Iterator
from unittest.mock import patch

import pytest

from maple.designer import __main__, server


@pytest.fixture
def session(tmp_path: Path) -> Iterator[tuple[int, dict[str, str]]]:
    listener, tokens = server.serve(tmp_path / "designer.db")
    assert listener.server_address[0] == "127.0.0.1"
    with listener:
        thread = Thread(target=listener.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield listener.server_port, tokens
        finally:
            listener.shutdown()
            thread.join()


def fetch(
    port: int,
    token: str = "",
    body: bytes = b'{"op":"list"}',
    path: str = "/api",
    method: str = "POST",
    **headers: str,
) -> tuple[int, dict[str, str], bytes]:
    connection = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        headers.setdefault("Content-Type", "application/json")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        connection.request(method, path, body if method == "POST" else None, headers)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def test_roles_and_origin(session: tuple[int, dict[str, str]]) -> None:
    port, tokens = session
    for role in ("editor", "auditor"):
        status, headers, data = fetch(
            port, tokens[role], Origin=f"http://127.0.0.1:{port}"
        )
        assert status == 200
        assert json.loads(data) == {"role": role, "versions": [], "runs": []}
        assert "Access-Control-Allow-Origin" not in headers
        assert headers["Cache-Control"] == "no-store"
    assert fetch(port)[0] == fetch(port, "invalid")[0] == 401
    assert fetch(port, tokens["editor"], Origin="null")[0] == 403
    assert fetch(port, tokens["editor"], Host="elsewhere.invalid")[0] == 403
    for op in ("save", "validate", "simulate"):
        assert fetch(port, tokens["auditor"], json.dumps({"op": op}).encode())[0] == 403


def test_strict_body(session: tuple[int, dict[str, str]]) -> None:
    port, tokens = session
    token = tokens["editor"]
    with patch.object(server.Studio, "request", return_value={}) as dispatch:
        for body in (
            b"[]",
            b"{}",
            b'{"op":[]}',
            b'{"op":"save","op":"list"}',
            b'{"op":"save","obj":{"k":0,"k":1}}',
            b'{"op":"list","key":NaN}',
            b'{"op":"list","key":1e999}',
            b'{"op":"\xff"}',
            b'{"op":"\\udfff"}',
            b'{"op":"list","x":' + b"[" * 65 + b"]" * 65 + b"}",
        ):
            assert fetch(port, token, body)[0] == 400
        for header in (
            {"Transfer-Encoding": "chunked"},
            {"Content-Type": "text/plain"},
            {"Content-Type": "application/json; charset=utf-16"},
            {"Content-Length": "0000013"},
            {"Expect": "100-continue"},
        ):
            assert fetch(port, token, b'{"op":"list"}', **header)[0] == 400
        exact = b'{"op":"list"}'.ljust(512 * 1024)
        assert fetch(port, token, exact + b" ")[0] == 400
        dispatch.assert_not_called()
        assert fetch(port, token, exact)[0] == 200
        dispatch.assert_called_once_with("editor", {"op": "list"})


def test_designer_request_limits(session: tuple[int, dict[str, str]]) -> None:
    port, tokens = session
    headers = {"Content-Type": "application/json; charset=utf-8"}
    with patch.object(server.Studio, "request", return_value={}) as dispatch:
        body = b'{"op":"list","x":' + b"[" * 64 + b"]" * 64 + b"}"
        headers["Content-Length"] = f"{len(body):06d}"
        assert fetch(port, tokens["editor"], body, **headers)[0] == 200
        dispatch.assert_called_once_with("editor", json.loads(body))


def test_no_secrets_in_errors_or_logs(
    session: tuple[int, dict[str, str]], capsys: pytest.CaptureFixture[str]
) -> None:
    port, tokens = session
    token = tokens["editor"]
    assert fetch(port, path=f"/api?token={token}")[0] == 404
    assert fetch(port, token, b'{"op":"invalid"}')[0] == 400
    with patch.object(server.Studio, "request", side_effect=RuntimeError(token)):
        status, _, data = fetch(port, token)
    assert status == 500
    assert token not in data.decode() + str(capsys.readouterr())


def test_static_allowlist(session: tuple[int, dict[str, str]]) -> None:
    port, tokens = session
    for path in ("/", "/style.css", "/canvas.css", "/app.js", "/canvas.js"):
        status, headers, data = fetch(port, method="GET", path=path)
        assert status == 200 and data
        assert all(token.encode() not in data for token in tokens.values())
        assert "script-src 'self';" in headers["Content-Security-Policy"]
        assert headers["Referrer-Policy"] == "no-referrer"
    for path in ("/index.html", "/../server.py", "/api", "/?token=invalid"):
        assert fetch(port, method="GET", path=path)[0] == 404


def test_cli_temporary_workspace(capsys: pytest.CaptureFixture[str]) -> None:
    with patch.object(sys, "argv", ["designer"]), patch.object(
        __main__, "serve"
    ) as launch:
        with patch.object(
            server.ThreadingHTTPServer, "serve_forever", side_effect=KeyboardInterrupt
        ):
            launch.side_effect = server.serve
            __main__.main()
    path, port = launch.call_args.args
    assert not path.parent.exists() and port == 0
    output = capsys.readouterr().out
    assert "Temporary workspace" in output
    for role in ("editor", "auditor"):
        assert f"{role}: http://127.0.0.1:" in output
    assert output.count("/#token=") == 2
