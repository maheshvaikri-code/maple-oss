"""Mailbox syntax and correlations at the explicit Core profile boundary."""

from typing import Any, Dict, Tuple

import pytest

from maple.core.mailbox.profile import (
    ParentRef,
    build_message,
    decode_message,
    encode_message,
    validate_message,
    validate_response,
)
from maple.core.mailbox.types import AgentAddress, MailboxError
from maple.core.message import Message

SOURCE = AgentAddress("research", "aroora.ai")
DEST = AgentAddress("harabot", "autonetes.ai")
ID = "0a320fc3-3199-465f-a6f2-000000000001"
REF = ParentRef(SOURCE.domain, ID)
TEXT = {"subject": "Invoice", "body": "Review"}
ACK = {"status": "DELIVERED"}
ERROR = {
    "errorType": "UNSUPPORTED_OPERATION",
    "message": "Unavailable",
    "details": {},
    "recoverable": False,
    "severity": "HIGH",
}


def request(kind: str = "TASK_REQUEST") -> Message:
    return build_message(
        kind,
        sender="a",
        receiver="b",
        source=SOURCE,
        destination=DEST,
        payload=TEXT,
        message_id=ID,
        timestamp="2026-12-23T16:00:01Z",
    )


def response(
    kind: str = "ACK",
    payload: Dict[str, Any] = ACK,
    parent: ParentRef = REF,
    extensions: Tuple[str, ...] = (),
) -> Message:
    return build_message(
        kind,
        sender="b",
        receiver="a",
        source=DEST,
        destination=SOURCE,
        parent=parent,
        payload=payload,
        extensions=extensions,
    )


def test_no_generated_defaults_or_unknown_header_fields() -> None:
    data = request().to_dict()
    for section in [data, data["header"], data["metadata"]["mailbox"]]:
        for field in list(section):
            value = section.pop(field)
            with pytest.raises(MailboxError):
                validate_message(data)
            section[field] = value
        section["unexpected"] = None
        with pytest.raises(MailboxError):
            validate_message(data)
        del section["unexpected"]


@pytest.mark.parametrize(
    "key,value",
    [
        ("sender", "a\n"),
        ("receiver", "research#aroora.ai"),
        ("sender", None),
        ("messageId", ID.upper()),
        ("messageId", ID.replace("-4", "-1")),
        ("messageId", 1),
        ("priority", "low"),
        ("messageType", "task_request"),
        ("timestamp", "2026-02-29T16:00:01Z"),
        ("timestamp", "2026-12-23T16:00:01"),
        ("timestamp", "2026-12-23T16:00:01+00:00"),
        ("timestamp", "2026-12-23T16:00:01.000000Z"),
        ("timestamp", "2026-12-23T16:00:01.123Z"),
        ("timestamp", None),
    ],
)
def test_reject_noncanonical_header(key: str, value: object) -> None:
    data = request().to_dict()
    data["header"][key] = value
    with pytest.raises(MailboxError):
        validate_message(data)


@pytest.mark.parametrize(
    "kind,payload",
    [
        ("ACK", {}),
        ("ACK", {"status": "ACCEPTED"}),
        ("TASK_RESULT", {**TEXT, "body": " \t"}),
        ("MESSAGE", {"body": "x"}),
        ("MESSAGE", {**TEXT, "packet": None}),
        ("MESSAGE", {**TEXT, "privateNote": "x"}),
        ("ERROR", {**ERROR, "recoverable": 1}),
        ("ERROR", {**ERROR, "errorType": "bad"}),
        ("ERROR", {**ERROR, "details": []}),
        ("ERROR", {**ERROR, "message": " "}),
    ],
)
def test_reject_invalid_payload(kind: str, payload: Dict[str, Any]) -> None:
    with pytest.raises(MailboxError):
        response(kind, payload)


def test_acceptance_requires_extension_at_every_boundary() -> None:
    ext = ("TASK_ACCEPTED",)
    with pytest.raises(MailboxError, match="UNSUPPORTED_OPERATION"):
        response(ext[0], {})
    accepted = response(ext[0], {}, extensions=ext)
    validate_response(accepted, request(), extensions=ext)
    raw = encode_message(accepted, extensions=ext)
    with pytest.raises(MailboxError, match="UNSUPPORTED_OPERATION"):
        decode_message(raw)
    with pytest.raises(MailboxError, match="UNSUPPORTED_OPERATION"):
        encode_message(request(), extensions=("TASK_FAILED",))


def test_parent_correlation_and_origin_required() -> None:
    data = response().to_dict()
    meta = data["metadata"]
    meta["correlationId"] = None
    with pytest.raises(MailboxError):
        validate_message(data)
    meta["correlationId"] = ID
    meta["mailbox"]["inReplyTo"]["origin"] = "AROORA.AI"
    with pytest.raises(MailboxError):
        validate_message(data)
    with pytest.raises(MailboxError):
        request("TASK_RESULT")
    with pytest.raises(MailboxError):
        response("TASK_REQUEST", TEXT)


def test_bind_direction_gateway_origin_and_id() -> None:
    task = request("STANDING_TASK")
    validate_response(response("TASK_RESULT", TEXT), task)
    incorrect = response("TASK_RESULT", TEXT)
    incorrect.metadata["mailbox"]["from"]["name"] = "other"
    changed = response()
    changed.receiver = "other"
    for msg in [
        incorrect,
        changed,
        response(parent=ParentRef("other.ai", ID)),
        response(parent=ParentRef(SOURCE.domain, str(changed.message_id))),
    ]:
        with pytest.raises(MailboxError, match="INVALID_RESPONSE"):
            validate_response(msg, task)


def test_no_recursion_or_completion_of_progress() -> None:
    for parent in [response(), response("ERROR", ERROR)]:
        ref = ParentRef(DEST.domain, str(parent.message_id))
        ack = build_message(
            "ACK",
            sender="a",
            receiver="b",
            source=SOURCE,
            destination=DEST,
            payload=ACK,
            parent=ref,
        )
        with pytest.raises(MailboxError):
            validate_response(ack, parent)
    with pytest.raises(MailboxError):
        validate_response(response("TASK_RESULT", TEXT), request("MESSAGE"))


def test_reply_chain_preserves_pair_even_for_same_direction() -> None:
    first = response("MESSAGE", TEXT)
    validate_response(first, request())
    second = response("MESSAGE", TEXT, ParentRef(DEST.domain, str(first.message_id)))
    validate_response(second, first)
    second.sender = "a"
    with pytest.raises(MailboxError):
        validate_response(second, first)


def test_preserve_unrelated_metadata_and_plain_json() -> None:
    data = request().to_dict()
    data["payload"]["packet"] = {
        "contextId": "ctx",
        "version": 1,
        "data": {"__tuple__": ["x"], "other": False},
    }
    data["metadata"]["trace"] = [True, None, 2]
    data["header"]["timestamp"] = "2026-12-23T16:00:01.010000Z"
    message = validate_message(data)
    raw = encode_message(message)
    assert decode_message(raw.decode()).to_dict() == data
    data["metadata"]["trace"].clear()
    assert encode_message(message) == raw


def test_envelope_bound_includes_wire_whitespace() -> None:
    message = request()
    limit = 256 * 1024
    message.payload["body"] += "x" * (limit - len(encode_message(message)))
    raw = encode_message(message)
    assert len(raw) == limit
    assert decode_message(raw).to_dict() == message.to_dict()
    with pytest.raises(MailboxError):
        decode_message(raw + b" ")
    message.payload["body"] += "x"
    with pytest.raises(MailboxError):
        encode_message(message)


def test_reject_private_notes_in_metadata_and_errors() -> None:
    msg = request()
    msg.metadata["trace"] = [{"private_notes": "local"}]
    with pytest.raises(MailboxError, match="INVALID_PAYLOAD"):
        encode_message(msg)
    with pytest.raises(MailboxError, match="INVALID_PAYLOAD"):
        response("ERROR", {**ERROR, "details": {"privateNote": "local"}})


def test_reject_noncanonical_domains_and_unsupported_profile() -> None:
    data = request().to_dict()
    box = data["metadata"]["mailbox"]
    box["to"]["domain"] = "AUTONETES.AI"
    with pytest.raises(MailboxError, match="INVALID_ADDRESS"):
        validate_message(data)
    box["to"] = DEST.to_dict()
    box["profile"] = "maple.mailbox/0.2"
    with pytest.raises(MailboxError, match="UNSUPPORTED_PROFILE"):
        validate_message(data)


def test_parent_id_cannot_be_reused_or_supplied_without_origin() -> None:
    data = response().to_dict()
    data["header"]["messageId"] = ID
    with pytest.raises(MailboxError, match="INVALID_PARENT"):
        validate_message(data)
    other = request().to_dict()
    other["metadata"]["correlationId"] = ID
    with pytest.raises(MailboxError, match="INVALID_CORRELATION"):
        validate_message(other)
