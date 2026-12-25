# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Opt-in outbound text operations. Only dispatch through the trusted Gateway."""

import json
import re
from http.client import HTTPSConnection
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Tuple

from .contract import ConnectError, Operation

__all__ = ["whatsapp", "telegram"]

_TIMEOUT_SECONDS = 10
_MAX_REPLY = 64 * 1024
_FIELDS = ("recipient", "text")


def _matches(pattern: str, value: object) -> bool:
    return type(value) is str and re.fullmatch(pattern, value) is not None


def _allowlist(
    recipients: Iterable[str], pattern: str, credential: str
) -> FrozenSet[str]:
    if isinstance(recipients, str) or not _matches(
        r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", credential
    ):
        raise ConnectError("invalid")
    allowed = set()
    try:
        for recipient in recipients:
            if not _matches(pattern, recipient):
                raise ConnectError("invalid")
            allowed.add(recipient)
    except TypeError:
        raise ConnectError("invalid") from None
    if not allowed:
        raise ConnectError("invalid")
    return frozenset(allowed)


def _message(args: Dict[str, str], allowed: FrozenSet[str]) -> Tuple[str, str]:
    recipient, text = args["recipient"], args["text"]
    if (
        recipient not in allowed
        or not text.strip()
        or len(text) > 1024
        or re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\ud800-\udfff]", text)
    ):
        raise ConnectError("invalid")
    return recipient, text


def _unique(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def _invalid_constant(value: str) -> None:
    raise ValueError


def _post(
    host: str, path: str, payload: Dict[str, Any], bearer: Optional[str] = None
) -> Dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    try:
        connection = HTTPSConnection(host, timeout=_TIMEOUT_SECONDS)
        try:
            body = json.dumps(payload).encode("utf-8")
            connection.request("POST", path, body=body, headers=headers)
            response = connection.getresponse()
            mime = response.getheader("Content-Type", "").split(";")[0]
            if response.status != 200 or mime.strip().lower() != "application/json":
                raise ValueError
            raw = response.read(_MAX_REPLY + 1)
            length = response.getheader("Content-Length")
            if len(raw) > _MAX_REPLY or (
                length is not None and int(length) != len(raw)
            ):
                raise ValueError
        finally:
            connection.close()
        reply = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_invalid_constant,
        )
    except Exception:
        # Transport exceptions can contain the bot token or the entire body.
        # Raise outside the exception handler to discard that private chain.
        reply = None
    if not isinstance(reply, dict) or "error" in reply:
        raise ConnectError("failed")
    return reply


def whatsapp(
    phone_number_id: str,
    version: str,
    recipients: Iterable[str],
    *,
    credential: str = "whatsapp",
) -> Operation:
    """Register a Graph sender for international numbers without a plus sign.

    Supply a numeric sender ID, version such as v23.0 and a secret alias.
    An invalid configuration raises ConnectError. Never retry an uncertain send.
    """
    if not _matches(r"[1-9][0-9]{0,19}", phone_number_id) or not _matches(
        r"v[1-9][0-9]?\.[0-9]", version
    ):
        raise ConnectError("invalid")
    allowed = _allowlist(recipients, r"[1-9][0-9]{6,14}", credential)

    def send(args: Dict[str, str], token: Optional[str]) -> Dict[str, str]:
        recipient, text = _message(args, allowed)
        if not _matches(r"[A-Za-z0-9._~+/-]{1,4096}={0,2}", token):
            raise ConnectError("failed")
        reply = _post(
            "graph.facebook.com",
            f"/{version}/{phone_number_id}/messages",
            {
                "messaging_product": "whatsapp",
                "to": recipient,
                "type": "text",
                "text": {"body": text, "preview_url": False},
            },
            token,
        )
        contacts = reply.get("contacts")
        if "contacts" in reply and (
            not isinstance(contacts, list)
            or len(contacts) != 1
            or not isinstance(contacts[0], dict)
            or contacts[0].get("input") != recipient
            or contacts[0].get("wa_id") != recipient
        ):
            raise ConnectError("failed")
        messages = reply.get("messages")
        if (
            reply.get("messaging_product") != "whatsapp"
            or not isinstance(messages, list)
            or len(messages) != 1
            or not isinstance(messages[0], dict)
            or messages[0].get("message_status", "accepted") != "accepted"
        ):
            raise ConnectError("failed")
        message_id = messages[0].get("id")
        if not isinstance(message_id, str) or not _matches(
            r"wamid\.[A-Za-z0-9_+/-]{1,256}={0,2}", message_id
        ):
            raise ConnectError("failed")
        return {"status": "accepted", "message_id": message_id}

    return Operation(
        "whatsapp.send",
        "Send an approved WhatsApp text.",
        _FIELDS,
        send,
        credential=credential,
    )


def telegram(recipients: Iterable[str], *, credential: str = "telegram") -> Operation:
    """Register a bot for signed decimal chat ID strings and a secret alias.

    An invalid configuration raises ConnectError. An accepted message ID
    does not indicate delivery. Never retry an uncertain send.
    """
    allowed = _allowlist(recipients, r"-?[1-9][0-9]{0,15}", credential)

    def send(args: Dict[str, str], token: Optional[str]) -> Dict[str, str]:
        recipient, text = _message(args, allowed)
        if not _matches(r"[1-9][0-9]{0,19}:[A-Za-z0-9_-]{1,128}", token):
            raise ConnectError("failed")
        reply = _post(
            "api.telegram.org",
            f"/bot{token}/sendMessage",
            {
                "chat_id": int(recipient),
                "text": text,
                "link_preview_options": {"is_disabled": True},
            },
        )
        result = reply.get("result")
        if reply.get("ok") is not True or not isinstance(result, dict):
            raise ConnectError("failed")
        chat = result.get("chat")
        message_id = result.get("message_id")
        if (
            not isinstance(chat, dict)
            or type(chat.get("id")) is not int
            or chat["id"] != int(recipient)
            or type(message_id) is not int
            or not 0 < message_id < 2**63
        ):
            raise ConnectError("failed")
        return {"status": "accepted", "message_id": str(message_id)}

    return Operation(
        "telegram.send",
        "Send an approved Telegram text.",
        _FIELDS,
        send,
        credential=credential,
    )
