"""Exercise private administrator, operator and SCIM boundaries."""

from __future__ import annotations

import base64
import json
import os
import secrets
import ssl
import time
from contextlib import contextmanager
from http.client import HTTPSConnection
from pathlib import Path
from threading import Thread
from typing import Any, Iterator
from unittest.mock import Mock, patch

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP

from tests.studio_issuer import Issuer
from tests.test_studio_identity import call, source
from tools._studio_auth import create_local
from tools._studio_directory import Directory
from tools._studio_identity import Admin, Identity, load_identity
from tools.management_studio import StudioServer
from tools.studio_directory import Provisioner

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Private POSIX directory")
SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:User"


@contextmanager
def serving(server: Any) -> Iterator[None]:
    with server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join(5)
            assert not thread.is_alive()


def change(directory: Directory, op: str, **fields: Any) -> str:
    return directory.change(
        "admin", directory.snapshot()["version"], dict(op=op, **fields)
    )


@pytest.fixture
def directory(tmp_path: Path) -> Directory:
    tmp_path.chmod(0o700)
    return Directory(tmp_path / "accounts.db", "northstar", create=True)


def account(directory: Directory) -> tuple[str, str]:
    org = change(directory, "organization", workspace="procurement", name="Purchasing")
    user = change(directory, "user", org=org, username="alex", active=True)
    role = change(directory, "role", org=org, name="Editors", access="author")
    change(directory, "assign", id=user, operator="writer", role=role)
    return user, role


def config(data: Mock | Admin) -> tuple[dict[str, Any], dict[str, str]]:
    password = secrets.token_urlsafe(20)
    seed = secrets.token_bytes(20)
    settings = create_local("alex", password, seed)
    return dict(
        mode="local",
        operator="admin" if isinstance(data, Admin) else "writer",
        tenant="northstar",
        workspace=data._workspace,
        role=data.role,
        settings=settings,
    ), dict(
        username="alex",
        password=password,
        code=TOTP(seed, 6, hashes.SHA1(), 30).generate(int(time.time())).decode(),
    )


@pytest.mark.parametrize("action", ["suspend", "revoke", "downgrade", "missing"])
def test_next_request_denied(action: str, directory: Directory, tmp_path: Path) -> None:
    uid, rid = account(directory)
    data = source()
    with patch("tools._studio_auth.time.time", return_value=12345678):
        cfg, fields = config(data)
        cfg["member"] = uid
        path = tmp_path / "profile.json"
        path.write_text(json.dumps(cfg))
        path.chmod(0o600)
        with pytest.raises(ValueError):
            load_identity(path, data)
        identity = load_identity(path, data, directory=directory)
        host = StudioServer(data, identity=identity)
        with serving(host):
            status, reply = call(host, "/auth/login", fields)
            assert status == 200
            token = reply["token"]
            assert call(host, "/api/snapshot", {}, token)[0] == 200
            assert call(host, "/api/directory", {"version": 1, "command": {}}, token)[
                0
            ] in (400, 403)
            other = Directory(tmp_path / "accounts.db", "northstar")
            snapshot = other.snapshot()
            assert token not in json.dumps(snapshot)
            if action == "suspend":
                change(other, "active", id=uid, active=False)
                change(other, "active", id=uid, active=True)
            elif action == "revoke":
                change(other, "revoke", id=snapshot["sessions"][0]["id"])
            elif action == "downgrade":
                change(other, "access", id=rid, access="read")
            else:
                (tmp_path / "accounts.db").rename(tmp_path / "moved")
            assert call(host, "/api/snapshot", {}, token)[0] == 403
            assert call(host, "/api/propose", {"draft": {}}, token)[0] == 403
            assert call(host, "/api/operations", {}, token)[0] == 403
            data.operations.assert_not_called()
            data.propose.assert_not_called()
            if action == "downgrade":
                with patch("tools._studio_auth.time.time", return_value=12345708):
                    fields["code"] = (
                        TOTP(
                            base64.b32decode(cfg["settings"]["secret"]),
                            6,
                            hashes.SHA1(),
                            30,
                        )
                        .generate(12345708)
                        .decode()
                    )
                    token = call(host, "/auth/login", fields)[1]["token"]
                    assert call(host, "/api/snapshot", {}, token)[1]["role"] == "reader"
                    assert call(host, "/api/propose", {"draft": {}}, token)[0] == 403
                    data.propose.assert_not_called()


def test_admin_is_separate(directory: Directory) -> None:
    admin = Admin(directory)
    with pytest.raises(ValueError):
        StudioServer(admin)
    with patch("tools._studio_auth.time.time", return_value=12345678):
        cfg, fields = config(admin)
        host = StudioServer(admin, identity=Identity(admin, cfg))
        with serving(host):
            assert call(host, "/api/snapshot", {})[0] == 403
            token = call(host, "/auth/login", fields)[1]["token"]
            snapshot = call(host, "/api/snapshot", {}, token)[1]
            assert snapshot["role"] == "administrator"
            cmd = dict(
                version=snapshot["version"],
                command=dict(op="organization", name="North", workspace="north"),
            )
            assert call(host, "/api/directory", cmd, token)[0] == 200
            assert call(host, "/api/directory", cmd, token)[0] == 409
            for action in ("propose", "inspect", "decide", "operations"):
                assert call(host, "/api/" + action, {}, token)[0] in (400, 403)
            assert call(host, "/auth/logout", {}, token)[0] == 200
            assert call(host, "/api/snapshot", {}, token)[0] == 403


def test_provisioning_tls(
    directory: Directory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = change(directory, "organization", name="Purchasing", workspace="procurement")
    monkeypatch.setenv("SSL_CERT_FILE", "")
    with Issuer(tmp_path):
        cert = tmp_path / "issuer.pem"
        key = tmp_path / "private.pem"
        key.chmod(0o600)
        server = Provisioner(directory, org, cert, key)
        tls = ssl.create_default_context(cafile=str(cert))
        with serving(server):

            def send(
                method: str, path: str, body: dict[str, Any], token: str
            ) -> tuple[int, dict[str, Any]]:
                conn = HTTPSConnection(
                    "127.0.0.1", server.server_port, timeout=4, context=tls
                )
                try:
                    conn.request(
                        method,
                        "/scim/v2/Users" + path,
                        json.dumps(body) if body else None,
                        {
                            "Authorization": "Bearer " + token,
                            "Content-Type": "application/scim+json",
                        },
                    )
                    reply = conn.getresponse()
                    raw = reply.read()
                    assert server.token.encode() not in raw
                    if reply.status == 201:
                        assert reply.getheader("Location")
                    return reply.status, json.loads(raw) if raw else {}
                finally:
                    conn.close()

            record = {"schemas": [SCHEMA], "userName": "blair", "active": True}
            assert send("POST", "", record, "wrong")[0] == 401
            assert (
                send("POST", "", {**record, "role": "reviewer"}, server.token)[0] == 400
            )
            status, created = send("POST", "", record, server.token)
            assert status == 201
            assert not directory.snapshot()["users"][0]["role"]
            path = "/" + created["id"]
            assert send("GET", path, {}, server.token)[1]["userName"] == "blair"
            assert send("DELETE", path, {}, server.token) == (204, {})
            assert send("GET", path, {}, server.token)[0] == 404


def test_provisioning_never_prints_bearer_to_pipe(directory: Directory) -> None:
    from tools.studio_directory import main

    argv = [
        "studio_directory",
        "--tenant",
        directory.tenant,
        "--directory",
        str(directory.path),
        "scim",
        "--org",
        "test",
        "--certificate",
        "not-used",
        "--key-file",
        "not-used",
    ]
    with patch("sys.argv", argv), patch("sys.stdout.isatty", return_value=False), patch(
        "tools.studio_directory.Provisioner"
    ) as start:
        with pytest.raises(SystemExit) as result:
            main()
        assert result.value.code == 2
        start.assert_not_called()
