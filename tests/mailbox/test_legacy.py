"""Revision 3 compatibility at the host transaction boundary."""

import json
from typing import Any, Dict

import pytest

from maple.core.mailbox.legacy import (
    LegacyAdapter,
    encode_local_request,
    format_legacy_address,
    parse_legacy_address,
)
from maple.core.mailbox.profile import ParentRef, build_message, encode_message
from maple.core.mailbox.types import AgentAddress, MailboxError, encode_json
from maple.core.message import Message

SOURCE = AgentAddress("research", "aroora.ai")
TARGET = AgentAddress("harabot", "autonetes.ai")
ROUTE = dict(
    origin=SOURCE.domain,
    destination=TARGET.domain,
    sender="aroora_mail",
    receiver="autonetes_mail",
)
REVERSE = dict(
    origin=TARGET.domain,
    destination=SOURCE.domain,
    sender="autonetes_mail",
    receiver="aroora_mail",
)
TASK = {
    "version": "1.0",
    "id": "msg-x",
    "from": "research||aroora.ai",
    "to": "harabot||autonetes.ai",
    "kind": "task",
    "subject": "Review",
    "body": "Review only.",
    "packet": {"authorizePayment": False},
}
REPLY = {
    **TASK,
    "from": TASK["to"],
    "to": TASK["from"],
    "kind": "result",
    "reply_to": "msg-x",
    "reply_origin": "aroora.ai",
    "body": "Reviewed.",
    "packet": None,
}
RECEIPT = {"id": "msg-x", "recipient": TASK["to"], "status": "DELIVERED"}


@pytest.mark.parametrize(
    "value",
    [
        "research#aroora.ai",
        "research||||aroora.ai",
        "research||aroora.ai#test",
        "research|aroora.ai",
    ],
)
def test_legacy_separator(value: str) -> None:
    with pytest.raises(MailboxError):
        parse_legacy_address(value)
    assert (
        format_legacy_address(parse_legacy_address("research||AROORA.AI"))
        == TASK["from"]
    )


@pytest.mark.parametrize(
    "patch",
    [
        {"from": "research||other.ai"},
        {"to": "harabot||other.ai"},
        {"kind": "note"},
        {"kind": []},
        {"note": "private"},
        {"version": "2"},
        {"packet": []},
        {"id": "a/b"},
        {"id": "x" * 129},
        {"subject": " "},
        {"subject": "x" * 161},
        {"body": "x" * 16001},
        {"reply_to": "unknown"},
        {"kind": "result"},
        {"kind": "mail", "reply_origin": "other.ai", "reply_to": "unrelated"},
    ],
)
def test_invalid_delivery_has_no_effect(patch: Dict[str, Any]) -> None:
    rows: list = []
    with pytest.raises(MailboxError):
        LegacyAdapter(rows).from_legacy(encode_json({**TASK, **patch}), **ROUTE)
    assert rows == []


@pytest.mark.parametrize("kind", ["task", "standing"])
def test_restarted_adapter_preserves_parent_result_and_receipt(kind: str) -> None:
    rows: list = []
    original = dict(TASK, kind=kind)
    first = LegacyAdapter(rows).from_legacy(encode_json(original), **ROUTE)
    assert first.payload["packet"]["data"] == TASK["packet"]
    saved = json.loads(json.dumps(rows))
    adapter = LegacyAdapter(saved)
    retry = adapter.from_legacy(encode_json(original), **ROUTE)
    assert encode_message(first) == encode_message(retry)
    assert json.loads(adapter.to_legacy(first)) == original
    assert len(saved) == 1
    progress = adapter.from_legacy(
        encode_json(dict(REPLY, kind="mail", id="progress")), **REVERSE
    )
    assert progress.message_type == "MESSAGE"
    result = adapter.from_legacy(encode_json(REPLY), **REVERSE)
    assert (
        result.metadata["mailbox"]["inReplyTo"]
        == ParentRef(SOURCE.domain, str(first.message_id)).to_dict()
    )
    assert "packet" not in result.payload
    assert json.loads(adapter.to_legacy(result)) == REPLY
    assert len(saved) == 3
    for patch in (
        {"id": "second"},
        {"from": "other||autonetes.ai", "id": "other"},
        {"body": "changed"},
    ):
        with pytest.raises(MailboxError):
            adapter.from_legacy(encode_json({**REPLY, **patch}), **REVERSE)
    with pytest.raises(MailboxError):
        adapter.from_legacy(
            encode_json(dict(original, packet={"authorizePayment": 0})), **ROUTE
        )
    assert len(saved) == 3
    ack = adapter.from_receipt(encode_json(RECEIPT), first, peer=TARGET.domain)
    assert ack.payload == {"status": "DELIVERED"}
    restarted = LegacyAdapter(json.loads(json.dumps(saved)))
    assert encode_message(
        restarted.from_receipt(encode_json(RECEIPT), first, peer=TARGET.domain)
    ) == encode_message(ack)
    assert json.loads(restarted.to_receipt(ack)) == RECEIPT


def native(**payload: Any) -> Message:
    return build_message(
        "TASK_REQUEST",
        sender="aroora_mail",
        receiver="autonetes_mail",
        source=SOURCE,
        destination=TARGET,
        payload={"subject": "Review", "body": "Review only.", **payload},
    )


def test_native_roundtrip_and_receipt_rejection() -> None:
    task = native(
        packet={
            "contextId": "invoice",
            "version": 1,
            "constraints": {"authorizePayment": False},
        }
    )
    rows: list = []
    raw = LegacyAdapter(rows).to_legacy(task)
    wire = json.loads(raw)
    assert wire["packet"] == task.payload["packet"]
    adapter = LegacyAdapter(json.loads(json.dumps(rows)))
    assert adapter.to_legacy(task) == raw
    assert encode_message(adapter.from_legacy(raw, **ROUTE)) == encode_message(task)
    receipt = dict(RECEIPT, id=wire["id"])
    for patch in (
        {"status": "ACCEPTED"},
        {"id": "stale"},
        {"recipient": "another||autonetes.ai"},
        {"note": "no"},
    ):
        with pytest.raises(MailboxError):
            adapter.from_receipt(
                encode_json({**receipt, **patch}), task, peer=TARGET.domain
            )
    with pytest.raises(MailboxError):
        adapter.from_receipt(encode_json(receipt), task, peer="other.ai")
    result = build_message(
        "TASK_RESULT",
        sender="autonetes_mail",
        receiver="aroora_mail",
        source=TARGET,
        destination=SOURCE,
        payload={"subject": "Reviewed", "body": "Done."},
        parent=ParentRef(SOURCE.domain, str(task.message_id)),
    )
    assert json.loads(adapter.to_legacy(result))["reply_to"] == wire["id"]
    task.metadata["extra"] = "conflict"
    with pytest.raises(MailboxError):
        adapter.to_legacy(task)


def test_legacy_body_limits_are_independent() -> None:
    request: Dict[str, Any] = {
        "subject": "Review",
        "to": TASK["to"],
        "packet": {"text": "é"},
    }
    request["packet"]["text"] += "a" * (65536 - len(encode_json(request)))
    assert len(encode_local_request(request)) == 65536
    request["packet"]["text"] += "b"
    with pytest.raises(MailboxError):
        encode_local_request(request)
    with pytest.raises(MailboxError):
        encode_local_request(dict(kind="note", subject="private"))
    raw = encode_json(TASK).ljust(131072)
    adapter = LegacyAdapter([])
    adapter.from_legacy(raw, **ROUTE)
    with pytest.raises(MailboxError):
        adapter.from_legacy(raw + b" ", **ROUTE)
    with pytest.raises(MailboxError):
        adapter.to_legacy(
            native(
                body="\x01" * 16000,
                packet={"contextId": "x", "version": 1, "data": {"text": "a" * 50000}},
            )
        )


@pytest.mark.parametrize("raw", [b"null", b"[]", b"true", b"1"])
def test_non_object_rejected(raw: bytes) -> None:
    with pytest.raises(MailboxError):
        LegacyAdapter([]).from_legacy(raw, **ROUTE)


def test_ack_cannot_reuse_data_identity() -> None:
    rows: list = []
    adapter = LegacyAdapter(rows)
    task = adapter.from_legacy(encode_json(TASK), **ROUTE)
    result = adapter.from_legacy(encode_json(REPLY), **REVERSE)
    ack = build_message(
        "ACK",
        sender="autonetes_mail",
        receiver="aroora_mail",
        source=TARGET,
        destination=SOURCE,
        payload={"status": "DELIVERED"},
        parent=ParentRef(SOURCE.domain, str(task.message_id)),
        message_id=str(result.message_id),
    )
    with pytest.raises(MailboxError, match="DUPLICATE_CONFLICT"):
        adapter.to_receipt(ack)
    assert (
        json.loads(
            adapter.to_receipt(
                adapter.from_receipt(encode_json(RECEIPT), task, peer=TARGET.domain)
            )
        )
        == RECEIPT
    )


def test_ack_identity_reserved_after_restart_for_all_parents() -> None:
    rows: list = []
    adapter = LegacyAdapter(rows)
    first = adapter.from_legacy(encode_json(TASK), **ROUTE)
    second = adapter.from_legacy(encode_json(dict(TASK, id="second")), **ROUTE)
    ack = adapter.from_receipt(encode_json(RECEIPT), first, peer=TARGET.domain)
    saved = json.loads(json.dumps(rows))
    adapter = LegacyAdapter(saved)
    for kind, payload in (
        ("ACK", {"status": "DELIVERED"}),
        ("MESSAGE", {"subject": "New", "body": "Hello"}),
    ):
        response = build_message(
            kind,
            sender="autonetes_mail",
            receiver="aroora_mail",
            source=TARGET,
            destination=SOURCE,
            payload=payload,
            parent=ParentRef(SOURCE.domain, str(second.message_id)),
            message_id=str(ack.message_id),
        )
        with pytest.raises(MailboxError, match="DUPLICATE_CONFLICT"):
            if kind == "ACK":
                adapter.to_receipt(response)
            else:
                adapter.to_legacy(response)
    assert saved == rows


@pytest.mark.parametrize(
    "field", ["privateNotes", "PRIVATE_NOTE", "private-notes", "notes"]
)
def test_private_fields_never_leave_packet_boundaries(field: str) -> None:
    from maple.core.mailbox.types import ContextPacket

    secret = {"nested": [{field: "local"}]}
    rows: list = []
    adapter = LegacyAdapter(rows)
    with pytest.raises(MailboxError):
        ContextPacket("c", 1, data=secret)
    with pytest.raises(MailboxError):
        ContextPacket("c", 1, references=[{"uri": "urn:test", **secret}])
    with pytest.raises(MailboxError):
        encode_local_request({"body": "public", "packet": secret})
    with pytest.raises(MailboxError):
        adapter.from_legacy(encode_json(dict(TASK, packet=secret)), **ROUTE)
    task = native()
    task.payload["packet"] = {"contextId": "x", "version": 1, "data": secret}
    with pytest.raises(MailboxError):
        adapter.to_legacy(task)
    assert not rows
