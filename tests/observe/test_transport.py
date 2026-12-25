"""Exercise authenticated offline exchange, including invalid signed data."""

from __future__ import annotations

import hmac
import json
import os
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from maple.observe.contract import Event
from maple.observe.ledger import Ledger
from maple.observe.transport import ingest, sign

KEY = bytes(range(32))
ONE = Event("tenant", "p", "one", "trace", 10, "agent", "ok", "agent")
TWO = replace(ONE, event_id="two")
BODY = json.dumps([ONE.to_dict()], sort_keys=True, separators=(",", ":")).encode()


def envelope(body: bytes) -> bytes:
    header = b"MAPLE-OBSERVE-1\n"
    mac = hmac.digest(KEY, header + body, "sha256")
    return header + mac.hex().encode() + b"\n" + body


@pytest.mark.parametrize(
    "key",
    [b"", bytes(31), bytes(33), "x" * 32, bytearray(32)],
    ids=["empty", "short", "long", "text", "mutable"],
)
def test_invalid_key(key: Any) -> None:
    with pytest.raises(ValueError):
        sign([ONE], key)
    with pytest.raises(ValueError):
        ingest(Mock(tenant="tenant"), envelope(BODY), producer="p", key=key)


def test_wire_and_limits() -> None:
    assert sign(iter([ONE]), KEY) == envelope(BODY)
    events = [replace(ONE, event_id=str(i)) for i in range(1001)]
    ledger = Mock(tenant="tenant")
    ledger.append.return_value = 1000
    assert ingest(ledger, sign(events[:-1], KEY), producer="p", key=KEY) == 1000
    ledger.append.assert_called_once_with(events[:-1])
    invalid: Any = None
    for batch in (
        [],
        [ONE, ONE],
        [ONE, replace(TWO, tenant="x")],
        [ONE, replace(TWO, producer="x")],
        events,
        [invalid],
    ):
        with pytest.raises(ValueError):
            sign(batch, KEY)


def test_authentication_precedes_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    ledger = Mock(tenant="tenant")
    wire = envelope(BODY)
    parser = Mock(side_effect=AssertionError)
    monkeypatch.setattr(json, "loads", parser)
    header, mac, body = wire.split(b"\n")
    for data in (
        b"",
        wire.replace(b"-1", b"-2"),
        wire.replace(mac, mac.upper()),
        header + b"\n" + hmac.digest(KEY, body, "sha256").hex().encode() + b"\n" + body,
        wire[:-1],
        wire + b"x",
        envelope(b"x" * (2**21)),
    ):
        with pytest.raises(ValueError):
            ingest(ledger, data, producer="p", key=KEY)
    with pytest.raises(ValueError):
        ingest(ledger, wire, producer="p", key=KEY[::-1])
    parser.assert_not_called()
    ledger.append.assert_not_called()


def test_signed_invalid_body_has_no_effect() -> None:
    ledger = Mock(tenant="tenant")
    for body in (
        b"[]",
        b"{}",
        b"[null]",
        b"[\xff]",
        b"[" * 5000,
        b"secret",
        BODY + b" ",
        BODY.replace(b"{", b'{"agent":"agent",'),
        BODY.replace(b'"workflow":""', b'"secret":""'),
        BODY.replace(b',"workflow":""', b""),
        BODY[:-1] + b"," + BODY[1:],
        BODY[:-1] + b"," + BODY[1:].replace(b'"p"', b'"q"'),
        *(
            BODY.replace(b'"retries":0', b'"retries":' + number)
            for number in (b"NaN", b"Infinity", b"-0", b"true", b"0.0", b"9" * 10000)
        ),
    ):
        with pytest.raises(ValueError) as exc:
            ingest(ledger, envelope(body), producer="p", key=KEY)
        assert "secret" not in str(exc.value)
    for event in (replace(ONE, tenant="x"), replace(ONE, producer="x")):
        with pytest.raises(ValueError):
            ingest(ledger, sign([event], KEY), producer="p", key=KEY)
    ledger.append.assert_not_called()


@pytest.mark.skipif(os.name != "posix", reason="requires POSIX private storage")
def test_replay_and_conflict_after_restart(tmp_path: Path) -> None:
    path = tmp_path / "db"
    wire = sign([ONE], KEY)
    assert ingest(Ledger(path, "tenant"), wire, producer="p", key=KEY) == 1
    ledger = Ledger(path, "tenant")
    assert ingest(ledger, wire, producer="p", key=KEY) == 0
    before = path.read_bytes()
    with pytest.raises(ValueError):
        ingest(
            ledger,
            sign([TWO, replace(ONE, status="error")], KEY),
            producer="p",
            key=KEY,
        )
    assert path.read_bytes() == before
    assert ledger.read() == [ONE]
