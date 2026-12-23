"""Address, JSON and inline packet contracts for maple.mailbox/0.1."""

from __future__ import annotations

import json
from typing import Any

import pytest

from maple.core.mailbox.types import (
    ADDRESS_SEPARATOR,
    AgentAddress,
    ContextPacket,
    MailboxError,
    decode_json,
    encode_json,
)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "#a.b",
        "research",
        "research#",
        "research##a.b",
        "research#a.b#c.d",
        "research||a.b",
        "research#x||a.b",
        "research＃a.b",
        "research%23a.b",
        "Research#a.b",
        "1research#a.b",
        "_research#a.b",
        "research #a.b",
        "rK#a.b",
        "research#K.b",
        "research#localhost",
        "research#x..y",
        "research#x.y.",
        "research#x.-y",
        "research#x-.y",
        "research#x.y:80",
        "research#x.y\n",
        "a" * 49 + "#a.b",
        "a#" + "x" * 64 + ".b",
        "a#" + "x." * 126 + "ab",
    ],
)
def test_invalid_address(text: str) -> None:
    with pytest.raises(MailboxError, match="^INVALID_ADDRESS$"):
        AgentAddress.parse(text)


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        "a#b.c",
        {"name": "a", "domain": 1},
        {"name": "a", "domain": "x.y", "alias": "b"},
    ],
)
def test_structured_address_requires_exact_pair(value: Any) -> None:
    with pytest.raises(MailboxError, match="INVALID_ADDRESS"):
        AgentAddress.from_dict(value)


def test_address_roundtrip() -> None:
    assert ADDRESS_SEPARATOR == "#"
    address = AgentAddress.parse("research#AROORA.Ai")
    assert str(address) == "research#aroora.ai"
    assert address.to_dict() == {"name": "research", "domain": "aroora.ai"}
    assert address == AgentAddress.from_dict(address.to_dict())
    assert address != AgentAddress("research", "autonetes.ai")
    assert address.url_component() == "research%23aroora.ai"
    longest = AgentAddress("a0._-" + "b" * 43, ("x" * 63 + ".") * 3 + "x" * 61)
    assert AgentAddress.parse(str(longest)) == longest


@pytest.mark.parametrize(
    "raw",
    [
        b'{"a":1,"a":2}',
        rb'{"nested":{"a":1,"\u0061":2}}',
        b"NaN",
        b"-Infinity",
        b"1e999",
        b"\xff",
        '"\ud800"',
        rb'"\ud800"',
        rb'{"\ud800":true}',
        b"null null",
        b"9" * 5000,
        b"[" * 2000 + b"]" * 2000,
        b"9007199254740992",
        b"-9007199254740992",
        None,
    ],
)
def test_invalid_wire_json(raw: Any) -> None:
    with pytest.raises(MailboxError) as failure:
        decode_json(raw, 65536)
    assert failure.value.code == "INVALID_JSON"


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        2**53,
        (),
        {1: 2},
        {"x": [b"bytes"]},
        {"\ud800": 0},
        "\ud800",
    ],
)
def test_invalid_outbound_json(value: Any) -> None:
    with pytest.raises(MailboxError, match="INVALID_JSON"):
        encode_json(value)


def test_json_container_and_transport_limits() -> None:
    raw = b"[" * 16 + b"1" + b"]" * 16
    assert encode_json(decode_json(raw, len(raw))) == raw
    with pytest.raises(MailboxError, match="INVALID_JSON"):
        decode_json(b"[" + raw + b"]", 100)
    with pytest.raises(MailboxError, match="TOO_LARGE"):
        decode_json('"é"', 3)
    with pytest.raises(MailboxError, match="TOO_LARGE"):
        decode_json(b"{} ", 2)
    cycle: list[Any] = []
    cycle.append(cycle)
    with pytest.raises(MailboxError, match="INVALID_JSON"):
        encode_json(cycle)


@pytest.mark.parametrize(
    "fields",
    [
        {"version": True},
        {"version": 1.0},
        {"version": 0},
        {"contextId": " "},
        {"contextId": None},
        {"objective": 1},
        {"instructions": "do"},
        {"instructions": [False]},
        {"constraints": []},
        {"references": [None]},
        {"references": [{"uri": " "}]},
        {"expectedOutput": None},
        {"privateNotes": "hidden"},
        {"context_id": "collision"},
    ],
)
def test_invalid_packet(fields: dict[str, Any]) -> None:
    with pytest.raises(MailboxError, match="INVALID_PACKET"):
        ContextPacket.from_dict({"contextId": "c", "version": 1, **fields})


def test_plain_json_packet_is_an_immutable_snapshot() -> None:
    value: dict[str, Any] = {
        "contextId": "invoice",
        "version": 2,
        "objective": "Compare",
        "instructions": ["Review"],
        "data": {"__tuple__": ["item"], "n": None, "number": 0.125},
        "constraints": {"authorizePayment": False},
        "expectedOutput": {"amount": "decimal string"},
        "references": [{"uri": "urn:invoice:4827", "mediaType": "application/json"}],
    }
    packet = ContextPacket.from_dict(value)
    assert packet.context_id == "invoice" and packet.version == 2
    assert packet.to_dict() == value
    value["data"].clear()
    packet.to_dict()["data"].clear()
    assert packet.to_dict()["data"]["__tuple__"] == ["item"]
    assert ContextPacket("c", 1, data=None) != ContextPacket("c", 1)
    assert ContextPacket("c", 1, data=False) != ContextPacket("c", 1, data=0)
    assert encode_json({"z": 1, "a": "é"}) == '{"a":"é","z":1}'.encode()


@pytest.mark.parametrize("size", [65535, 65536, 65537])
def test_packet_size_counts_utf8_and_references(size: int) -> None:
    value: dict[str, Any] = {
        "contextId": "é",
        "version": 1,
        "references": [{"uri": "urn:x:"}],
    }

    def wire() -> bytes:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()

    extra = size - len(wire())
    value["references"][0]["uri"] += "é" * (extra // 2) + "a" * (extra % 2)
    assert len(wire()) == size
    if size > 65536:
        with pytest.raises(MailboxError, match="PACKET_TOO_LARGE"):
            ContextPacket.from_dict(value)
    else:
        assert ContextPacket.from_dict(value).to_dict() == value


@pytest.mark.parametrize("value", [None, [], {}, {"version": 1}, {"contextId": "c"}])
def test_packet_has_no_inbound_defaults(value: Any) -> None:
    with pytest.raises(MailboxError, match="INVALID_PACKET"):
        ContextPacket.from_dict(value)
