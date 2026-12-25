# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic business operations through the Core registry and HTTP serializer."""

import json
import sys
from collections import Counter
from http.client import HTTPSConnection
from typing import Any, List
from unittest.mock import Mock, patch

import pytest
from test_business_crm import CASES as CRM
from test_business_erp import CASES as ERP
from test_business_finance import CASES as FINANCE
from test_phase2 import Wire

from maple.connect import (
    ConnectError,
    Gateway,
    business_inventory,
    business_reader,
    data_inventory,
    developer_inventory,
)
from maple.connect.__main__ import main
from maple.connect.business import _PROFILES

CASES = {**CRM, **ERP, **FINANCE}


def test_catalog(capsys: Any) -> None:
    rows = business_inventory()
    assert len(rows) == len(CASES) == len(_PROFILES) == 50
    assert Counter(r["category"] for r in rows) == {"crm": 17, "erp": 16, "finance": 17}
    assert {r["operation"] for r in rows} == {name + ".read" for name in CASES}
    assert (
        len({r["operation"] for r in rows + data_inventory() + developer_inventory()})
        == 125
    )
    rows[0]["parameters"].clear()
    assert business_inventory()[0]["parameters"]
    with patch.object(sys, "argv", ["connect", "business", "FINANCE"]), patch.object(
        HTTPSConnection, "connect"
    ) as network:
        assert main() == 0
        assert json.loads(capsys.readouterr().out) == [
            r for r in rows if r["category"] == "finance"
        ]
        network.assert_not_called()
    assert business_inventory("!" * 128) == []
    with pytest.raises(ConnectError, match="invalid"):
        business_inventory("!" * 129)


@pytest.mark.parametrize("name", CASES)
def test_approved_read(name: str) -> None:
    profile = _PROFILES[name]
    parts, raw = CASES[name]
    host = None if profile.host else "reader.example"
    targets = {"chosen": parts}
    op = business_reader(name, targets, host=host, credential="scoped")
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


@pytest.mark.parametrize("name", CASES)
def test_configuration_and_failure_redaction(name: str) -> None:
    parts, raw = CASES[name]
    host = None if _PROFILES[name].host else "reader.example"
    with pytest.raises(ConnectError, match="invalid"):
        business_reader(
            name, {"chosen": parts}, host="override.example" if not host else None
        )
    with pytest.raises(ConnectError, match="invalid"):
        business_reader(name, {"chosen": (*parts[:-1], "../other")}, host=host)
    op = business_reader(name, {"chosen": parts}, host=host)
    args = {"resource": "chosen"}
    with patch.object(HTTPSConnection, "connect") as dial:
        with pytest.raises(ConnectError, match="failed"):
            op.handler(args, "fixture\r\nX: injected")
        dial.assert_not_called()
    secret = "user:fixture" if _PROFILES[name].auth == "basic" else "fixture"
    for status, reply in [(302, raw), (200, dict(raw, error="private-content"))]:
        wire = Wire(status, json.dumps(reply).encode())
        with patch.object(
            HTTPSConnection, "connect", lambda c: setattr(c, "sock", wire)
        ):
            with pytest.raises(ConnectError, match="^failed$") as exc:
                op.handler(args, secret)
        assert exc.value.__context__ is None
        assert bytes(wire.written).count(b"GET ") == 1
