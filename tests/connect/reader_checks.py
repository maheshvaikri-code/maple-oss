# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Common conformance checks for fixed business and workplace readers."""

import json
from http.client import HTTPSConnection
from typing import Callable, List
from unittest.mock import Mock, patch

import pytest
from test_phase2 import Wire

from maple.connect import ConnectError, Gateway, Operation
from maple.connect.devops.profile import Data, Parts, Profile


def check_approved_read(
    name: str,
    reader: Callable[..., Operation],
    profile: Profile,
    parts: Parts,
    raw: Data,
) -> None:
    host = None if profile.host else "reader.example"
    targets = {"chosen": parts}
    op = reader(name, targets, host=host, credential="scoped")
    targets.clear()
    assert op.approval and op.fields == ("resource",)
    grant = ("lab", "staff", op.name)
    audit = Mock(return_value=None)
    approve = Mock(return_value=False)
    resolve = Mock(
        return_value="user:fixture" if profile.auth == "basic" else "fixture"
    )
    gw = Gateway([op], [grant], audit=audit, approve=approve, resolve=resolve)
    registry = gw.registry("lab", "staff")
    args = {"resource": "chosen"}
    assert not gw.search("other", "staff")
    assert gw.search("lab", "staff")[0].credential is None
    wire = Wire(200, json.dumps(dict(raw, private="synthetic-canary")).encode())
    destinations: List[str] = []

    def attach(connection: HTTPSConnection) -> None:
        destinations.append(connection.host)
        setattr(connection, "sock", wire)

    with patch.object(HTTPSConnection, "connect", attach):
        with pytest.raises(ConnectError, match="denied"):
            gw.call("other", "staff", op.name, args)
        approve.assert_not_called()
        assert registry.execute(op.name, args).is_err()
        approve.assert_called_once_with(*grant, args)
        resolve.assert_not_called()
        approve.return_value = True
        assert registry.execute(op.name, dict(args, url="https://example.org")).is_err()
        resolve.assert_not_called()
        with pytest.raises(ConnectError, match="failed"):
            gw.call(*grant, {"resource": "unknown"})
        assert not destinations
        result = registry.execute(op.name, args).unwrap()
        assert result == profile.project(raw, parts) and len(result) == 1
        assert type(next(iter(result.values()))) in (bool, int, str)
        assert "synthetic-canary" not in repr(result)
        resolve.assert_called_with("lab", "scoped")
        assert destinations == [profile.host or host]
    assert audit.call_args.args[3] == "success"
    for private in ("chosen", "fixture", "synthetic-canary"):
        assert private not in repr(audit.call_args_list)
    request = bytes(wire.written)
    assert request.startswith(
        f"GET {profile.path.format(*parts)} HTTP/1.1\r\n".encode()
    )
    assert request.endswith(b"\r\n\r\n")
    lines = request.split(b"\r\n")
    assert b"Host: " + destinations[0].encode() in lines
    auth = profile.auth
    if auth.startswith("header:"):
        expected = auth[7:] + ": fixture"
    elif auth == "basic":
        expected = "Authorization: Basic dXNlcjpmaXh0dXJl"
    else:
        assert auth == "bearer"
        expected = "Authorization: Bearer fixture"
    assert lines.count(expected.encode()) == 1
    for key, value in profile.headers:
        assert f"{key}: {value}".encode() in lines


def check_configuration_and_failure_redaction(
    name: str,
    reader: Callable[..., Operation],
    profile: Profile,
    parts: Parts,
    raw: Data,
) -> None:
    host = None if profile.host else "reader.example"
    with pytest.raises(ConnectError, match="invalid"):
        reader(name, {"chosen": parts}, host="override.example" if not host else None)
    with pytest.raises(ConnectError, match="invalid"):
        reader(name, {"chosen": (*parts[:-1], "../other")}, host=host)
    op = reader(name, {"chosen": parts}, host=host)
    args = {"resource": "chosen"}
    with patch.object(HTTPSConnection, "connect") as dial:
        with pytest.raises(ConnectError, match="failed"):
            op.handler(args, "fixture\r\nX: injected")
        dial.assert_not_called()
    secret = "user:fixture" if profile.auth == "basic" else "fixture"
    for status, reply in [(302, raw), (200, dict(raw, error="private-content"))]:
        wire = Wire(status, json.dumps(reply).encode())
        with patch.object(
            HTTPSConnection, "connect", lambda c: setattr(c, "sock", wire)
        ):
            with pytest.raises(ConnectError, match="^failed$") as exc:
                op.handler(args, secret)
        assert exc.value.__context__ is None
        assert bytes(wire.written).count(b"GET ") == 1
