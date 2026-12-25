"""End-to-end data_reader profile checks through the real HTTP serializer."""

import json
import sys
from http.client import HTTPSConnection
from typing import Any, List
from unittest.mock import Mock, patch

import pytest
from test_data_cloud import CASES as CLOUD
from test_data_databases import CASES as DATABASES
from test_data_storage import CASES as STORAGE
from test_phase2 import Wire

from maple.connect import ConnectError, Gateway, data_inventory, data_reader
from maple.connect.__main__ import main
from maple.connect.data import _PROFILES, _SQL

CASES = {**STORAGE, **DATABASES, **CLOUD}
HEADERS = {
    "basic": b"Authorization: Basic dXNlcjpmaXh0dXJl",
    "bearer": b"Authorization: Bearer fixture",
    "token": b"Authorization: token fixture",
    "private-token": b"PRIVATE-TOKEN: fixture",
    "x-redmine-api-key": b"X-Redmine-API-Key: fixture",
    "circle-token": b"Circle-Token: fixture",
}


@pytest.mark.parametrize("provider", CASES)
def test_scoped_data_reader_read(provider: str) -> None:
    profile = _PROFILES[provider]
    parts, raw = CASES[provider]
    resources = {"service": parts}
    host = None if profile.host else "ci.example"
    op = data_reader(provider, resources, host=host)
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
        if profile.auth.startswith("header:"):
            assert profile.auth[7:].encode() + b": fixture" in headers
        else:
            assert HEADERS[profile.auth] in headers
    for key, value in profile.headers:
        assert f"{key}: {value}".encode() in headers


def test_catalog(capsys: Any) -> None:
    rows = data_inventory()
    assert len(rows) == 50
    assert {r["operation"] for r in rows} == {
        k + ".read" for k in [*CASES, *_SQL, "s3"]
    }
    assert [
        sum(r["category"] == k for r in rows) for k in ("database", "storage", "cloud")
    ] == [20, 15, 15]
    with patch.object(sys, "argv", ["connect", "data", "POSTGRESQL"]):
        assert main() == 0
        assert json.loads(capsys.readouterr().out) == [
            r for r in rows if r["operation"] == "postgresql.read"
        ]


ARGS = {"resource": "lab"}
TARGET = ("lab", "widgets")


@pytest.mark.parametrize(
    "slug,bind",
    [
        ("postgresql", "%s"),
        ("mysql", "%s"),
        ("sqlserver", "?"),
        ("oracle", ":1"),
        ("snowflake", "%s"),
    ],
)
def test_sql(slug: str, bind: str) -> None:
    factory = Mock()
    db = factory.return_value
    cursor = db.cursor.return_value
    op = data_reader(slug, {"lab": TARGET}, connect=factory)
    grant = ("tenant", "staff", op.name)
    audit = Mock(return_value=None)
    gw = Gateway(
        [op],
        [grant],
        audit=audit,
        approve=lambda *_: True,
        resolve=lambda *_: "fixture",
    )
    with pytest.raises(ConnectError):
        gw.call(*grant, {"resource": "widgets"})
    factory.assert_not_called()
    cursor.fetchone.side_effect = [(*TARGET, 2), None]
    assert gw.call(*grant, ARGS) == {"column_count": 2}
    factory.assert_called_once_with("fixture")
    statement, params = cursor.execute.call_args.args
    assert (
        params == TARGET
        and "widgets" not in statement
        and bind in statement
        and statement.startswith("SELECT ")
    )
    cursor.close.assert_called_once()
    db.close.assert_called_once()
    assert "fixture" not in repr(audit.call_args_list)
    for rows in [
        [None],
        [("other", "widgets", 2)],
        [(*TARGET, True)],
        [(*TARGET, 0)],
        [(*TARGET, 2), (*TARGET, 3)],
        [ValueError("fixture")],
    ]:
        cursor.fetchone.side_effect = rows
        with pytest.raises(ConnectError, match="^failed$"):
            gw.call(*grant, ARGS)
    assert cursor.close.call_count == db.close.call_count == 7


S3 = {"lab": ("demo-bucket", "us-east-1", "folder/demo.zip")}
URL = (
    "https://demo-bucket.s3.us-east-1.amazonaws.com/folder/demo.zip?"
    "X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=fixture&X-Amz-Date=20261225T120000Z&"
    "X-Amz-Expires=60&X-Amz-SignedHeaders=host&X-Amz-Signature=synthetic"
)


@pytest.mark.parametrize(
    "bad",
    [
        URL.replace("demo-bucket", "other"),
        URL.replace("demo.zip", "other"),
        URL.replace("https", "http"),
        URL + "&X-Amz-Expires=3",
        URL + "&prefix=x",
        URL + "#x",
        URL.replace("host", "other"),
        URL.split("&")[0],
    ],
)
def test_s3_reject_before_connect(bad: str) -> None:
    op = data_reader("s3", S3)
    with patch.object(HTTPSConnection, "connect") as dial, pytest.raises(
        ConnectError, match="^failed$"
    ):
        op.handler(ARGS, bad)
    dial.assert_not_called()


@pytest.mark.parametrize(
    "status,extra",
    [
        (200, b""),
        (302, b""),
        (403, b""),
        (200, b"Content-Range: bytes 1-3/10\r\n"),
        (200, b"Content-Length: 3\r\n"),
    ],
)
def test_head(status: int, extra: bytes) -> None:
    wire = Wire(status, b"abc")
    wire.reply = wire.reply.replace(b"Connection:", extra + b"Connection:")
    op = data_reader("s3", S3)
    grant = ("tenant", "staff", op.name)
    audit = Mock(return_value=None)
    gw = Gateway(
        [op], [grant], audit=audit, approve=lambda *_: True, resolve=lambda *_: URL
    )
    with patch.object(HTTPSConnection, "connect", lambda c: setattr(c, "sock", wire)):
        if status == 200 and not extra:
            assert gw.call(*grant, ARGS) == {"size_bytes": 3}
        else:
            with pytest.raises(ConnectError, match="^failed$"):
                gw.call(*grant, ARGS)
    request = bytes(wire.written)
    assert request.startswith(
        b"HEAD /folder/demo.zip?" + URL.split("?")[1].encode() + b" HTTP/1.1"
    )
    assert (
        request.count(b"HEAD ") == 1
        and b"Host: demo-bucket.s3.us-east-1.amazonaws.com" in request
    )
    assert "synthetic" not in repr(audit.call_args_list)


def test_closed_config() -> None:
    cases: List[Any] = [
        ("s3", {**S3, "other": S3["lab"]}),
        ("s3", {"lab": ("demo-bucket", "us-east-1", "../demo")}),
        ("postgresql", {"lab": TARGET}),
        ("unknown", {}),
    ]
    for slug, resources in cases:
        with pytest.raises(ConnectError):
            data_reader(slug, resources)
