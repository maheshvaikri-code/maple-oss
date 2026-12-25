"""End-to-end developer profile checks through the real HTTP serializer."""

import json
import sys
from http.client import HTTPSConnection
from typing import Any, List
from unittest.mock import Mock, patch

import pytest
from test_devops_delivery import CASES as DELIVERY
from test_devops_platform import CASES as PLATFORM
from test_devops_source import CASES as SOURCE
from test_phase2 import Wire

from maple.connect import ConnectError, Gateway, developer, developer_inventory
from maple.connect.__main__ import main
from maple.connect.devops import _PROFILES

CASES = {**SOURCE, **DELIVERY, **PLATFORM}
HEADERS = {
    "basic": b"Authorization: Basic dXNlcjpmaXh0dXJl",
    "bearer": b"Authorization: Bearer fixture",
    "token": b"Authorization: token fixture",
    "private-token": b"PRIVATE-TOKEN: fixture",
    "x-redmine-api-key": b"X-Redmine-API-Key: fixture",
    "circle-token": b"Circle-Token: fixture",
}


@pytest.mark.parametrize("provider", CASES)
def test_scoped_developer_read(provider: str) -> None:
    profile = _PROFILES[provider]
    parts, raw = CASES[provider]
    resources = {"service": parts}
    host = None if profile.host else "ci.example"
    op = developer(provider, resources, host=host)
    resources.clear()
    grant = ("demo", "reader", provider + ".read")
    approval = Mock(return_value=False)
    audit = Mock(return_value=None)
    resolver = Mock(
        return_value="user:fixture" if profile.auth == "basic" else "fixture"
    )
    gateway = Gateway([op], [grant], audit=audit, approve=approval, resolve=resolver)
    assert op.approval and op.fields == ("resource",)
    assert gateway.search("other", "reader") == []
    assert gateway.search("demo", "reader")[0].credential is None
    registry = gateway.registry("demo", "reader")
    args = {"resource": "service"}
    wire = Wire(200, json.dumps({**raw, "secret": "private-content"}).encode())
    hosts: List[str] = []

    def attach(client: HTTPSConnection) -> None:
        hosts.append(client.host)
        setattr(client, "sock", wire)

    with patch.object(HTTPSConnection, "connect", attach):
        with pytest.raises(ConnectError, match="denied"):
            gateway.call("other", "reader", op.name, args)
        assert registry.execute(op.name, args).is_err()
        resolver.assert_not_called()
        approval.return_value = True
        with pytest.raises(ConnectError, match="^failed$"):
            gateway.call(*grant, {"resource": "unknown"})
        assert audit.call_args.args[3] == "failed"
        for invalid in (
            {"resource": "other"},
            {**args, "url": "https://invalid.example"},
        ):
            assert registry.execute(op.name, invalid).is_err()
        assert not hosts
        result = registry.execute(op.name, args).unwrap()
        assert result == profile.project(raw, parts)
        assert result and all(
            type(value) in (bool, int, str) for value in result.values()
        )
        assert "private-content" not in repr(result)
        assert hosts == [profile.host or host]
    assert "service" not in repr(audit.call_args_list)
    assert "fixture" not in repr(audit.call_args_list)
    approval.assert_called_with(*grant, args)
    request = bytes(wire.written)
    headers, body = request.split(b"\r\n\r\n")
    assert headers.startswith(
        f"GET {profile.path.format(*parts)} HTTP/1.1\r\n".encode()
    )
    assert b"Host: " + hosts[0].encode() in headers and not body
    assert b"MAPLE-Connect/" in headers
    if profile.auth == "none":
        resolver.assert_not_called()
        assert b"Authorization:" not in headers and b"fixture" not in headers
    else:
        resolver.assert_called_with("demo", provider)
        assert HEADERS[profile.auth] in headers
    for key, value in profile.headers:
        assert f"{key}: {value}".encode() in headers


@pytest.mark.parametrize(
    "host",
    [
        None,
        "",
        "https://host",
        "host/path",
        "me@host",
        "host:0",
        "a..b",
        "host:65536",
        "host?x",
        "host\r\nX: y",
        "host#frag",
        "host: 32",
        "/",
        "a" * 64,
    ],
)
def test_reject_bad_host(host: Any) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        developer("kubernetes", {"service": ("default", "web")}, host=host)


@pytest.mark.parametrize(
    "value",
    ["", ".", "..", "x/y", "%2f", "x?y", "x#z", "x\\a", "x\n", "a" * 129, 1, None],
)
def test_resource_component_boundary(value: Any) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        developer("github", {"service": ("demo", value)})


def test_operator_configuration() -> None:
    assert (
        developer(
            "kubernetes",
            {"prod": ("stable", "app")},
            host="cluster.example:6443",
            credential="cluster",
        ).credential
        == "cluster"
    )
    with pytest.raises(ConnectError):
        developer("npm", {"app": ("demo",)}, credential="alias")
    with pytest.raises(ConnectError):
        developer("github", {"app": ("demo", "service")}, host="other.example")
    with pytest.raises(ConnectError):
        developer("github", {"app": ("missing",)})
    with pytest.raises(ConnectError):
        developer("github", {})
    with pytest.raises(ConnectError):
        developer("unregistered", {"app": ("x",)})


def test_cli_inventory(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert len(CASES) == len(_PROFILES) == len(developer_inventory()) == 25
    assert len(developer_inventory("DELIVERY")) == 8
    assert not developer_inventory("unknown-provider")
    monkeypatch.setattr(sys, "argv", ["connect", "devops", "GitHub"])
    with patch.object(HTTPSConnection, "connect") as network:
        assert main() == 0
        result = json.loads(capsys.readouterr().out)
        assert len(result) == 1 and result[0]["operation"] == "github.read"
        network.assert_not_called()


@pytest.mark.parametrize(
    "status,body",
    [
        (302, b"{}"),
        (403, b"{}"),
        (429, b"{}"),
        (200, b'{"id":1,"id":2}'),
        (200, b'{"error":"private"}'),
        (200, b"[]"),
        (200, b"{" + b" " * 1048576 + b"}"),
        (200, b"\xff"),
        (200, b'{"id":NaN}'),
    ],
)
def test_reject_broken_response(status: int, body: bytes) -> None:
    op = developer("npm", {"lib": ("name",)})
    wire = Wire(status, body)
    with patch.object(
        HTTPSConnection, "connect", lambda conn: setattr(conn, "sock", wire)
    ):
        with pytest.raises(ConnectError, match="failed") as failed:
            op.handler({"resource": "lib"}, None)
        assert failed.value.__context__ is None
    assert wire.written.count(b"GET ") == 1


def test_integer_token_limit_before_conversion() -> None:
    op = developer("npm", {"test": ("widget",)})
    raw = b'{"name":"widget","version":"1.0","unused":' + b"8" * 1000 + b"}"
    wire = Wire(200, raw)
    with patch.object(
        HTTPSConnection, "connect", lambda conn: setattr(conn, "sock", wire)
    ):
        with pytest.raises(ConnectError):
            op.handler({"resource": "test"}, None)
