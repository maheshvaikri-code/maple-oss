"""Exercise enterprise Studio through the loopback HTTP boundary."""

from __future__ import annotations

import http.client
import json
import os
import secrets
import time
from pathlib import Path
from threading import Thread
from typing import Any, Iterator
from unittest.mock import Mock, patch

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP

from tools._studio_auth import create_local
from tools._studio_identity import Identity, load_identity
from tools.management_studio import StudioServer


def source() -> Mock:
    data = Mock(role="author", _tenant="northstar", _workspace="procurement")
    data._operator.user = "writer"
    data.snapshot.return_value = {"version": 1}
    return data


@pytest.fixture
def account(tmp_path: Path) -> Iterator[tuple[Path, dict[str, str]]]:
    key = secrets.token_bytes(20)
    password = secrets.token_urlsafe(24)
    path = tmp_path / "private.json"
    path.write_text(
        json.dumps(
            dict(
                mode="local",
                role="author",
                tenant="northstar",
                workspace="procurement",
                operator="writer",
                settings=create_local("alex", password, key),
            )
        )
    )
    path.chmod(0o600)
    now = int(time.time())
    with patch("tools._studio_auth.time.time", return_value=now):
        yield_code = TOTP(key, 6, hashes.SHA1(), 30).generate(now).decode()
        yield path, dict(username="alex", password=password, code=yield_code)


@pytest.fixture
def host(account: tuple[Path, dict[str, str]]) -> Iterator[StudioServer]:
    data = source()
    with StudioServer(
        data, identity=Identity(data, json.loads(account[0].read_text()))
    ) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join(3)


def call(
    host: StudioServer,
    path: str,
    body: dict[str, Any] | None = None,
    token: str = "",
    origin: str | None = None,
) -> tuple[int, dict[str, Any]]:
    conn = http.client.HTTPConnection("127.0.0.1", host.server_port, timeout=4)
    headers = {"Origin": origin or host.origin, "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        conn.request(
            "GET" if body is None else "POST",
            path,
            None if body is None else json.dumps(body),
            headers,
        )
        reply = conn.getresponse()
        assert reply.getheader("Cache-Control") == "no-store"
        if reply.status == 429:
            assert reply.getheader("Retry-After") == "60"
        return reply.status, json.loads(reply.read())
    finally:
        conn.close()


def test_identity_file_and_scope(account: tuple[Path, dict[str, str]]) -> None:
    path, _ = account
    if os.name != "posix":
        with pytest.raises(ValueError):
            load_identity(path, source())
        return
    config = json.loads(path.read_text())
    for field in ("role", "tenant", "workspace", "operator", "mode", "extra"):
        path.write_text(json.dumps({**config, field: "elsewhere"}))
        with pytest.raises(ValueError):
            load_identity(path, source())
    path.write_text(json.dumps(config))
    path.chmod(0o644)
    with pytest.raises(ValueError):
        load_identity(path, source())
    path.chmod(0o600)
    link = path.with_suffix(".link")
    link.symlink_to(path)
    with pytest.raises((ValueError, OSError)):
        load_identity(link, source())
    os.link(path, path.with_suffix(".copy"))
    with pytest.raises(ValueError):
        load_identity(path, source())


def test_login_logout_and_scope(
    host: StudioServer, account: tuple[Path, dict[str, str]]
) -> None:
    _, fields = account
    assert call(host, "/auth/mode") == (
        200,
        dict(mode="local", role="author", tenant="northstar", workspace="procurement"),
    )
    assert not host.token
    assert call(host, "/api/snapshot", {}) == (403, {})
    assert call(host, "/auth/login", fields, origin="https://elsewhere.invalid") == (
        403,
        {},
    )
    assert call(host, "/auth/login", {**fields, "role": "reviewer"})[0] == 400
    assert call(
        host, "/auth/login", {**fields, "password": secrets.token_urlsafe(16)}
    ) == (403, {})
    status, result = call(host, "/auth/login", fields)
    assert status == 200 and set(result) == {"token"}
    token = result["token"]
    assert call(host, "/auth/login", fields) == (403, {})
    assert call(host, "/api/snapshot", {}, token) == (200, {"version": 1})
    assert call(
        host, "/api/decide", dict(change="x", approve=True, confirmation="y"), token
    ) == (403, {})
    assert call(host, "/auth/logout", {}, token) == (200, {})
    assert call(host, "/api/snapshot", {}, token) == (403, {})


def test_idle_timeout_on_refresh(
    host: StudioServer, account: tuple[Path, dict[str, str]]
) -> None:
    with patch("tools._studio_auth.time.monotonic", return_value=1) as clock:
        token = call(host, "/auth/login", account[1])[1]["token"]
        clock.return_value = 501
        assert call(host, "/auth/activity", {}, token)[0] == 200
        clock.return_value = 1101
        assert call(host, "/api/snapshot", {}, token)[0] == 200
        assert call(host, "/auth/check", {}, token)[0] == 200
        clock.return_value = 1401
        assert call(host, "/auth/check", {}, token)[0] == 403


def test_limit(host: StudioServer) -> None:
    for _ in range(5):
        assert call(
            host, "/auth/login", dict(username="other", password="", code="")
        ) == (403, {})
    assert call(host, "/auth/login", dict(username="other", password="", code="")) == (
        429,
        {},
    )


def test_enroll_account(tmp_path: Path) -> None:
    from tools._studio_identity import enroll

    path = tmp_path / "operator.json"
    if os.name != "posix":
        with pytest.raises(ValueError):
            enroll(path, "alex", "northstar", "procurement", "writer", "author")
        return
    seed = secrets.token_bytes(20)
    password = secrets.token_urlsafe(20)
    now = int(time.time())
    code = TOTP(seed, 6, hashes.SHA1(), 30).generate(now).decode()
    with (
        patch("tools._studio_identity.sys.stdin.isatty", return_value=True),
        patch("tools._studio_identity.sys.stderr.isatty", return_value=True),
        patch("tools._studio_identity.token_bytes", return_value=seed),
        patch("tools._studio_identity.getpass", side_effect=[password, password, code]),
        patch("tools._studio_auth.time.time", return_value=now),
        patch("builtins.print"),
    ):
        enroll(path, "alex", "northstar", "procurement", "writer", "author")
    assert path.stat().st_mode & 0o777 == 0o600
    assert password not in path.read_text()
    assert load_identity(path, source()).mode == "local"
