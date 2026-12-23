"""Strict mailbox syntax. Hosts authenticate, authorize and persist separately."""

import re
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Collection, Dict, Optional, Union

from ..message import Message
from ..types import AgentID, MessageID, Priority
from .types import (
    AgentAddress,
    ContextPacket,
    MailboxError,
    decode_json,
    encode_json,
    normalize_domain,
)

PROFILE = "maple.mailbox/0.1"
_ASSIGNMENTS = frozenset({"TASK_REQUEST", "STANDING_TASK"})
_DATA = _ASSIGNMENTS | {"MESSAGE", "TASK_RESULT"}
REQUIRED_KINDS = _DATA | {"ACK", "ERROR"}
_HEADER = {"messageId", "timestamp", "sender", "receiver", "priority", "messageType"}
_PRIORITIES = tuple(item.value for item in Priority)
_MAX_BYTES = 256 * 1024


@dataclass(frozen=True)
class ParentRef:
    """The immediate parent's canonical origin and UUIDv4, scoped together."""

    origin: str
    message_id: str

    def __post_init__(self) -> None:
        if (
            normalize_domain(self.origin) != self.origin
            or not isinstance(self.message_id, str)
            or not MessageID.validate(self.message_id)
        ):
            raise MailboxError("INVALID_PARENT")

    def to_dict(self) -> Dict[str, str]:
        """Render this reference for metadata.mailbox.inReplyTo."""
        return {"origin": self.origin, "messageId": self.message_id}


def _check_header(header: Dict[str, Any], extensions: Collection[str]) -> None:
    if (
        not isinstance(header, dict)
        or header.keys() != _HEADER
        or not all(isinstance(value, str) for value in header.values())
    ):
        raise MailboxError("INVALID_HEADER")
    if (
        not isinstance(extensions, Collection)
        or isinstance(extensions, (str, bytes, dict))
        or any(item != "TASK_ACCEPTED" for item in extensions)
    ):
        raise MailboxError("UNSUPPORTED_OPERATION")
    kind = header["messageType"]
    if kind not in REQUIRED_KINDS and kind not in extensions:
        raise MailboxError("UNSUPPORTED_OPERATION")
    if (
        not MessageID.validate(header["messageId"])
        or header["priority"] not in _PRIORITIES
    ):
        raise MailboxError("INVALID_HEADER")
    for endpoint in (header["sender"], header["receiver"]):
        if not AgentID.validate(endpoint) or endpoint.endswith("\n"):
            raise MailboxError("INVALID_HEADER")
    # Core serializes naive UTC with exactly six fractional digits when nonzero.
    stamp = header["timestamp"]
    try:
        parsed = datetime.fromisoformat(stamp[:-1])
    except ValueError as error:
        raise MailboxError("INVALID_HEADER") from error
    if parsed.tzinfo is not None or parsed.isoformat() + "Z" != stamp:
        raise MailboxError("INVALID_HEADER")


def _check_private_fields(value: object) -> None:
    if isinstance(value, list):
        for item in value:
            _check_private_fields(item)
    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower().replace("_", "").replace("-", "") in (
                "note",
                "notes",
                "privatenote",
                "privatenotes",
            ):
                raise MailboxError("INVALID_PAYLOAD")
            _check_private_fields(item)


def _check_metadata(meta: Dict[str, Any], kind: str, message_id: str) -> None:
    if not isinstance(meta, dict) or not isinstance(meta.get("mailbox"), dict):
        raise MailboxError("INVALID_ENVELOPE")
    box = meta["mailbox"]
    if box.get("profile") != PROFILE:
        raise MailboxError("UNSUPPORTED_PROFILE")
    if box.keys() - {"profile", "from", "to", "inReplyTo"}:
        raise MailboxError("INVALID_ENVELOPE")
    for key in ("from", "to"):
        address = AgentAddress.from_dict(box.get(key))
        if address.to_dict() != box[key]:
            raise MailboxError("INVALID_ADDRESS")
    _check_private_fields(meta)
    if "inReplyTo" not in box:
        if kind not in _ASSIGNMENTS and kind != "MESSAGE":
            raise MailboxError("INVALID_PARENT")
        if "correlationId" in meta:
            raise MailboxError("INVALID_CORRELATION")
        return
    ref = box["inReplyTo"]
    if (
        kind in _ASSIGNMENTS
        or not isinstance(ref, dict)
        or ref.keys() != {"origin", "messageId"}
    ):
        raise MailboxError("INVALID_PARENT")
    parent = ParentRef(ref["origin"], ref["messageId"])
    if parent.message_id == message_id:
        raise MailboxError("INVALID_PARENT")
    if meta.get("correlationId") != parent.message_id:
        raise MailboxError("INVALID_CORRELATION")


def _check_payload(payload: Dict[str, Any], kind: str) -> None:
    if not isinstance(payload, dict):
        raise MailboxError("INVALID_PAYLOAD")
    if kind in _DATA:
        if (
            payload.keys() - {"subject", "body", "packet"}
            or not isinstance(payload.get("subject"), str)
            or not isinstance(payload.get("body"), str)
            or (kind == "TASK_RESULT" and not payload["body"].strip())
        ):
            raise MailboxError("INVALID_PAYLOAD")
        if "packet" in payload:
            ContextPacket.from_dict(payload["packet"])
    elif kind == "ERROR":
        if (
            payload.keys()
            != {"errorType", "message", "details", "recoverable", "severity"}
            or not isinstance(payload["errorType"], str)
            or not re.fullmatch("[A-Z][A-Z0-9_]{0,63}", payload["errorType"])
            or not isinstance(payload["message"], str)
            or not payload["message"].strip()
            or not isinstance(payload["details"], dict)
            or not isinstance(payload["recoverable"], bool)
            or payload["severity"] not in _PRIORITIES
        ):
            raise MailboxError("INVALID_PAYLOAD")
        _check_private_fields(payload["details"])
    elif payload != ({"status": "DELIVERED"} if kind == "ACK" else {}):
        raise MailboxError("INVALID_PAYLOAD")


def _check(data: Dict[str, Any], extensions: Collection[str]) -> None:
    if not isinstance(data, dict) or data.keys() != {"header", "payload", "metadata"}:
        raise MailboxError("INVALID_ENVELOPE")
    header = data["header"]
    _check_header(header, extensions)
    _check_metadata(data["metadata"], header["messageType"], header["messageId"])
    _check_payload(data["payload"], header["messageType"])


def _checked_bytes(data: Dict[str, Any], extensions: Collection[str]) -> bytes:
    raw = encode_json(data)
    if len(raw) > _MAX_BYTES:
        raise MailboxError("TOO_LARGE")
    _check(data, extensions)
    return raw


def validate_message(
    data: Dict[str, Any], *, extensions: Collection[str] = ()
) -> Message:
    """Check a complete plain JSON object and return an independent Core message."""
    _checked_bytes(data, extensions)
    return Message.from_dict(deepcopy(data))


def decode_message(
    raw: Union[bytes, str], *, extensions: Collection[str] = ()
) -> Message:
    """Decode strict UTF-8 JSON within the wire and compact envelope limits."""
    data = decode_json(raw, _MAX_BYTES)
    _checked_bytes(data, extensions)
    return Message.from_dict(data)


def encode_message(message: Message, *, extensions: Collection[str] = ()) -> bytes:
    """Revalidate a potentially mutable Core message and return compact UTF-8."""
    try:
        data = message.to_dict()
    except (AttributeError, TypeError) as error:
        raise MailboxError("INVALID_ENVELOPE") from error
    return _checked_bytes(data, extensions)


def build_message(
    kind: str,
    *,
    sender: str,
    receiver: str,
    source: AgentAddress,
    destination: AgentAddress,
    payload: Dict[str, Any],
    parent: Optional[ParentRef] = None,
    message_id: Optional[str] = None,
    timestamp: Optional[str] = None,
    extensions: Collection[str] = (),
) -> Message:
    """Create outbound mail. Persist and reuse its encoding for every retry."""
    if not isinstance(source, AgentAddress) or not isinstance(
        destination, AgentAddress
    ):
        raise MailboxError("INVALID_ADDRESS")
    box: Dict[str, Any] = {
        "profile": PROFILE,
        "from": source.to_dict(),
        "to": destination.to_dict(),
    }
    meta: Dict[str, Any] = {"mailbox": box}
    if parent is not None:
        if not isinstance(parent, ParentRef):
            raise MailboxError("INVALID_PARENT")
        box["inReplyTo"] = parent.to_dict()
        meta["correlationId"] = parent.message_id
    if timestamp is None:
        timestamp = datetime.now(timezone.utc).replace(tzinfo=None).isoformat() + "Z"
    header = {
        "messageType": kind,
        "messageId": str(MessageID()) if message_id is None else message_id,
        "timestamp": timestamp,
        "sender": sender,
        "receiver": receiver,
        "priority": Priority.MEDIUM.value,
    }
    return validate_message(
        {"header": header, "metadata": meta, "payload": payload}, extensions=extensions
    )


def validate_response(
    response: Message, parent: Message, *, extensions: Collection[str] = ()
) -> None:
    """Bind two validated messages to one parent, logical pair and gateway pair."""
    encode_message(response, extensions=extensions)
    encode_message(parent, extensions=extensions)
    original = parent.metadata["mailbox"]
    reply = response.metadata["mailbox"]
    if parent.message_type in ("ACK", "ERROR") or reply.get("inReplyTo") != {
        "origin": original["from"]["domain"],
        "messageId": str(parent.message_id),
    }:
        raise MailboxError("INVALID_RESPONSE")
    if (
        response.message_type in ("TASK_ACCEPTED", "TASK_RESULT")
        and parent.message_type not in _ASSIGNMENTS
    ):
        raise MailboxError("INVALID_RESPONSE")
    route = ((original["from"], parent.sender), (original["to"], parent.receiver))
    actual = ((reply["from"], response.sender), (reply["to"], response.receiver))
    # Legacy follow-ups may continue in the original direction.
    if actual != route[::-1] and not (
        response.message_type == "MESSAGE" and actual == route
    ):
        raise MailboxError("INVALID_RESPONSE")
