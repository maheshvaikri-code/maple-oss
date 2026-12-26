"""Offline Vault KV v2 boundary checks."""

import json
from typing import Any
from unittest.mock import Mock, call

import pytest

from maple.connect import devops
from maple.connect.contract import ConnectError
from maple.connect.vault import VaultResolver

HOST = "vault.example:8200"
BINDINGS = {("east", "crm"): ("kv", "team/app", "api.key")}


def payload(value: Any = "sample", **changes: Any) -> bytes:
    metadata = {"destroyed": False, "deletion_time": "", "version": 1}
    metadata.update(changes)
    return json.dumps(
        {"data": {"data": {"api.key": value}, "metadata": metadata}}
    ).encode()


@pytest.fixture
def https(monkeypatch: pytest.MonkeyPatch) -> Mock:
    factory = Mock()
    monkeypatch.setattr(devops, "HTTPSConnection", factory)
    response = factory.return_value.getresponse.return_value
    response.status = 200
    response.getheader.side_effect = {"Content-Type": "application/json"}.get
    response.read.return_value = payload()
    return factory


@pytest.mark.parametrize(
    "host",
    ["https://vault", "a@b", "a/b", "a:0", "a:65536", "a:１２", "a..b", "é", "a\n"],
)
def test_invalid_authority(host: str) -> None:
    with pytest.raises(ConnectError, match="^invalid$"):
        VaultResolver(host, BINDINGS, Mock())


@pytest.mark.parametrize(
    "bindings",
    [
        {"ab": ("kv", "app", "key")},
        {("a", "../b"): ("kv", "app", "key")},
        {("a", "b"): "abc"},
        {("a", "b"): ("kv/b", "app", "key")},
        {("a", "b"): ("kv", "team/../app", "key")},
        {("a", "b"): ("kv", "team//app", "key")},
        {("a", "b"): ("kv", "app?version=2", "key")},
        {("a", "b"): ("kv", "%2f", "key")},
        {("a", "b"): ("kv", "app", "")},
    ],
)
def test_invalid_bindings(bindings: Any) -> None:
    with pytest.raises(ConnectError, match="^invalid$"):
        VaultResolver(HOST, bindings, Mock())


def test_bound_requests_are_uncached_and_isolated(https: Mock) -> None:
    bindings = BINDINGS.copy()
    token = Mock(side_effect=["first", "second"])
    resolve = VaultResolver(HOST, bindings, token)
    bindings.clear()
    for tenant, alias in [("west", "crm"), ("east", "other")]:
        with pytest.raises(ConnectError, match="^failed$"):
            resolve(tenant, alias)
    token.assert_not_called()
    https.assert_not_called()
    connection = https.return_value
    response = connection.getresponse.return_value
    response.read.side_effect = [payload("one"), payload("x" * 16384)]
    assert resolve("east", "crm") == "one"
    assert resolve("east", "crm") == "x" * 16384
    assert token.call_args_list == [call("east")] * 2
    assert https.call_args_list == [call(HOST, timeout=10)] * 2
    assert connection.request.call_args_list == [
        call(
            "GET",
            "/v1/kv/data/team/app",
            headers={"Accept": "application/json", "X-Vault-Token": value},
        )
        for value in ["first", "second"]
    ]
    assert connection.close.call_count == 2


@pytest.mark.parametrize(
    "bad",
    [
        "",
        " ",
        "a\r\nb",
        "é",
        None,
        pytest.param("x" * 16385, id="oversize"),
        RuntimeError("private"),
    ],
)
def test_token_failure_is_private_and_offline(https: Mock, bad: Any) -> None:
    resolve = VaultResolver(HOST, BINDINGS, Mock(side_effect=[bad]))
    with pytest.raises(ConnectError, match="^failed$") as error:
        resolve("east", "crm")
    assert error.value.__context__ is None
    https.assert_not_called()


@pytest.mark.parametrize(
    "raw",
    [
        b"{}",
        b"\xff",
        pytest.param(b" " * (1024 * 1024) + payload(), id="oversize-body"),
        payload().replace(b'"version":', b'"version":0,"version":'),
        payload().replace(b'"metadata"', b'"missing"'),
        payload().replace(b'"api.key"', b'"other"'),
        payload(destroyed=True),
        payload(destroyed=0),
        payload(deletion_time="yesterday"),
        payload(version=True),
        payload(version=0),
        payload(version=1.5),
        payload(extra=float("nan")),
        payload(" "),
        payload("a\nb"),
        payload(None),
        pytest.param(payload("x" * 16385), id="oversize-secret"),
    ],
)
def test_invalid_reply_is_redacted(https: Mock, raw: bytes) -> None:
    response = https.return_value.getresponse.return_value
    response.read.return_value = raw
    with pytest.raises(ConnectError, match="^failed$") as error:
        VaultResolver(HOST, BINDINGS, Mock(return_value="sample"))("east", "crm")
    assert error.value.__context__ is None
    response.read.assert_called_once_with(1024 * 1024 + 1)
    https.return_value.close.assert_called_once()


@pytest.mark.parametrize("status", [307, 403, 500, None])
def test_no_redirect_or_retry(https: Mock, status: Any) -> None:
    connection = https.return_value
    response = connection.getresponse.return_value
    response.status = status
    if status is None:
        connection.request.side_effect = TimeoutError("private")
    with pytest.raises(ConnectError, match="^failed$") as error:
        VaultResolver(HOST, BINDINGS, Mock(return_value="sample"))("east", "crm")
    assert error.value.__context__ is None
    connection.request.assert_called_once()
    connection.close.assert_called_once()
    response.read.assert_not_called()
