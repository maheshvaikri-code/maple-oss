# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Explicit translation for AgentInbox revision 3 peer envelopes and receipts.

The host authenticates and authorizes both routes. Work on a transaction-local
snapshot of the trusted mapping rows. Commit these alongside inbox/outbox and
deduplication state before emitting bytes, discard on rollback. Include parents
and their results in the snapshot and serialize competing transactions. Keep
the rows private and retain them for the lifetime of retries and references.
"""

import re
from copy import deepcopy
from typing import Any, Dict, List, Optional
from uuid import uuid4

from ..message import Message
from .profile import (
    ParentRef,
    build_message,
    encode_message,
    validate_message,
    validate_response,
)
from .types import (
    AgentAddress,
    MailboxError,
    check_private_fields,
    decode_json,
    encode_json,
)

__all__ = [
    "LegacyAdapter",
    "parse_legacy_address",
    "format_legacy_address",
    "encode_local_request",
]

_LOCAL_LIMIT = 65536
_PEER_LIMIT = 131072
_RECEIPT_LIMIT = 4096
_SEPARATOR = "||"
_KINDS = {
    "mail": "MESSAGE",
    "standing": "STANDING_TASK",
    "task": "TASK_REQUEST",
    "result": "TASK_RESULT",
}
_NATIVE = {value: key for key, value in _KINDS.items()}
_Object = Dict[str, Any]


def parse_legacy_address(value: str) -> AgentAddress:
    """Parse a revision 3 address and normalize its domain."""
    if not isinstance(value, str) or value.count(_SEPARATOR) != 1:
        raise MailboxError("INVALID_ADDRESS")
    name, domain = value.split(_SEPARATOR)
    return AgentAddress(name, domain)


def format_legacy_address(address: AgentAddress) -> str:
    """Render an address for revision 3 only."""
    return address.name + _SEPARATOR + address.domain


def _bounded(data: _Object, limit: int) -> bytes:
    raw = encode_json(data)
    if len(raw) > limit:
        raise MailboxError("TOO_LARGE")
    return raw


def _text(value: object, maximum: int, required: bool = True) -> None:
    if (
        not isinstance(value, str)
        or len(value) > maximum
        or (required and not value.strip())
    ):
        raise MailboxError("INVALID_LEGACY")


def _content(data: _Object, body_required: bool) -> None:
    _text(data.get("body", ""), 16000, body_required)
    if data.get("packet") is not None and not isinstance(data["packet"], dict):
        raise MailboxError("INVALID_LEGACY")


def encode_local_request(data: _Object) -> bytes:
    """Encode a revision 3 send, reply or completion body with its own size cap.

    The host selects the local route and supplies the local parent row ID.
    """
    if not isinstance(data, dict) or data.keys() - {
        "to",
        "subject",
        "kind",
        "request_id",
        "body",
        "packet",
    }:
        raise MailboxError("INVALID_LEGACY")
    if data.get("kind", "mail") not in ("mail", "task", "standing"):
        raise MailboxError("INVALID_LEGACY")
    if "to" in data or "subject" in data or "kind" in data:
        parse_legacy_address(data.get("to", ""))
        _text(data.get("subject"), 160)
        _content(data, False)
    else:
        _content(data, True)
    _text(data.get("request_id", ""), 128, False)
    raw = _bounded(data, _LOCAL_LIMIT)
    check_private_fields(data)
    return raw


def _delivery(data: _Object) -> None:
    if not isinstance(data, dict) or data.keys() - {
        "version",
        "id",
        "from",
        "to",
        "kind",
        "subject",
        "body",
        "packet",
        "reply_to",
        "reply_origin",
    }:
        raise MailboxError("INVALID_LEGACY")
    kind = data.get("kind")
    if data.get("version") != "1.0" or not isinstance(kind, str) or kind not in _KINDS:
        raise MailboxError("INVALID_LEGACY")
    _text(data.get("subject"), 160)
    _content(data, kind == "result")
    for key in ("id", "reply_to"):
        if key == "id" or key in data:
            _text(data.get(key), 128)
            if not re.fullmatch(r"[a-zA-Z0-9._-]+", data[key]):
                raise MailboxError("INVALID_LEGACY")
    if "reply_to" in data or "reply_origin" in data or kind == "result":
        _text(data.get("reply_origin"), 253)
        if kind not in ("mail", "result") or "reply_to" not in data:
            raise MailboxError("INVALID_LEGACY")


def _receipt(row: _Object) -> _Object:
    wire = row["legacy"]
    return {"status": "DELIVERED", "id": wire["id"], "recipient": wire["to"]}


def _ref(native: _Object) -> ParentRef:
    return ParentRef(
        native["metadata"]["mailbox"]["from"]["domain"], native["header"]["messageId"]
    )


class LegacyAdapter:
    """Translate against a host-owned list of JSON rows, updating it on success.

    Recreate with the same rows on restart. Each row holds a normalized peer
    envelope, its native counterpart and, once translated, the delivery ACK.
    """

    def __init__(self, rows: List[_Object]) -> None:
        self._rows = rows

    def _find(
        self, origin: str, identity: str, *, legacy: bool = False
    ) -> Optional[_Object]:
        for row in self._rows:
            key = _ref(row["native"])
            if key.origin != origin:
                continue
            if (row["legacy"]["id"] if legacy else key.message_id) == identity:
                return row
        return None

    def _parent(self, ref: _Object) -> _Object:
        row = self._find(ref["origin"], ref["messageId"])
        if row is None:
            raise MailboxError("UNKNOWN_PARENT")
        return row

    def _check_unused(self, key: ParentRef) -> None:
        if self._find(key.origin, key.message_id) or any(
            "ack" in row and _ref(row["ack"]) == key for row in self._rows
        ):
            raise MailboxError("DUPLICATE_CONFLICT")

    def _remember(
        self, wire: _Object, native: Message, parent: Optional[_Object]
    ) -> None:
        if parent is not None:
            validate_response(native, validate_message(parent["native"]))
            if native.message_type == "TASK_RESULT" and any(
                row["legacy"]["kind"] == "result"
                and row["native"]["metadata"]["mailbox"]["inReplyTo"]
                == native.metadata["mailbox"]["inReplyTo"]
                for row in self._rows
            ):
                raise MailboxError("RESULT_CONFLICT")
        key = _ref(native.to_dict())
        self._check_unused(key)
        if self._find(key.origin, wire["id"], legacy=True):
            raise MailboxError("DUPLICATE_CONFLICT")
        self._rows.append(deepcopy({"native": native.to_dict(), "legacy": wire}))

    def from_legacy(
        self, raw: bytes, *, origin: str, destination: str, sender: str, receiver: str
    ) -> Message:
        """Import bytes using authenticated origin, local domain and gateway IDs."""
        wire = decode_json(raw, _PEER_LIMIT)
        _delivery(wire)
        source = parse_legacy_address(wire.get("from", ""))
        target = parse_legacy_address(wire.get("to", ""))
        if (
            source.domain != origin
            or target.domain != destination
            or origin == destination
        ):
            raise MailboxError("INVALID_ROUTE")
        wire.update(
            {"from": format_legacy_address(source), "to": format_legacy_address(target)}
        )
        wire.setdefault("body", "")
        wire.setdefault("packet", None)
        row = self._find(origin, wire["id"], legacy=True)
        if row is not None:
            header = row["native"]["header"]
            if (sender, receiver) != (
                header["sender"],
                header["receiver"],
            ) or encode_json(wire) != encode_json(row["legacy"]):
                raise MailboxError("DUPLICATE_CONFLICT")
            return validate_message(row["native"])

        parent = None
        if "reply_to" in wire:
            parent = self._find(wire["reply_origin"], wire["reply_to"], legacy=True)
            if parent is None:
                raise MailboxError("UNKNOWN_PARENT")
        payload = {"subject": wire["subject"], "body": wire["body"]}
        identity = str(uuid4())
        if wire["packet"] is not None:
            payload["packet"] = {
                "contextId": "legacy-" + identity,
                "version": 1,
                "data": wire["packet"],
            }
        native = build_message(
            _KINDS[wire["kind"]],
            sender=sender,
            receiver=receiver,
            source=source,
            destination=target,
            payload=payload,
            message_id=identity,
            parent=_ref(parent["native"]) if parent else None,
        )
        self._remember(wire, native, parent)
        return native

    def to_legacy(self, message: Message) -> bytes:
        """Export one validated data message, preserving its complete packet."""
        raw = encode_message(message)
        key = _ref(message.to_dict())
        row = self._find(key.origin, key.message_id)
        if row is not None:
            if encode_json(row["native"]) != raw:
                raise MailboxError("DUPLICATE_CONFLICT")
            return _bounded(row["legacy"], _PEER_LIMIT)
        if message.message_type not in _NATIVE or message.metadata.keys() - {
            "mailbox",
            "correlationId",
        }:
            raise MailboxError("UNSUPPORTED_OPERATION")
        mailbox = message.metadata["mailbox"]
        if key.origin == mailbox["to"]["domain"]:
            raise MailboxError("INVALID_ROUTE")
        wire = {
            "version": "1.0",
            "id": "msg-" + uuid4().hex,
            "from": format_legacy_address(AgentAddress.from_dict(mailbox["from"])),
            "to": format_legacy_address(AgentAddress.from_dict(mailbox["to"])),
            "kind": _NATIVE[message.message_type],
            "subject": message.payload["subject"],
            "body": message.payload["body"],
            "packet": message.payload.get("packet"),
        }
        parent = None
        if "inReplyTo" in mailbox:
            ref = mailbox["inReplyTo"]
            parent = self._parent(ref)
            wire.update(reply_origin=ref["origin"], reply_to=parent["legacy"]["id"])
        _delivery(wire)
        result = _bounded(wire, _PEER_LIMIT)
        self._remember(wire, message, parent)
        return result

    def from_receipt(self, raw: bytes, parent: Message, *, peer: str) -> Message:
        """Map an authenticated revision 3 receipt for the exact saved delivery."""
        encoded = encode_message(parent)
        key = _ref(parent.to_dict())
        row = self._parent(key.to_dict())
        mailbox = parent.metadata["mailbox"]
        if (
            peer != mailbox["to"]["domain"]
            or encoded != encode_json(row["native"])
            or decode_json(raw, _RECEIPT_LIMIT) != _receipt(row)
        ):
            raise MailboxError("INVALID_RECEIPT")
        if "ack" in row:
            return validate_message(row["ack"])
        ack = build_message(
            "ACK",
            sender=row["native"]["header"]["receiver"],
            receiver=row["native"]["header"]["sender"],
            source=AgentAddress.from_dict(mailbox["to"]),
            destination=AgentAddress.from_dict(mailbox["from"]),
            parent=key,
            payload={"status": "DELIVERED"},
        )
        self._check_unused(_ref(ack.to_dict()))
        row["ack"] = deepcopy(ack.to_dict())
        return ack

    def to_receipt(self, ack: Message) -> bytes:
        """Export a verified delivery ACK. Release bytes only after host commit."""
        raw = encode_message(ack)
        if ack.message_type != "ACK":
            raise MailboxError("INVALID_RECEIPT")
        row = self._parent(ack.metadata["mailbox"]["inReplyTo"])
        validate_response(ack, validate_message(row["native"]))
        if "ack" in row and raw != encode_json(row["ack"]):
            raise MailboxError("DUPLICATE_CONFLICT")
        if "ack" not in row:
            self._check_unused(_ref(ack.to_dict()))
        result = _bounded(_receipt(row), _RECEIPT_LIMIT)
        row["ack"] = deepcopy(ack.to_dict())
        return result
