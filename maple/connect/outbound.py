# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Shared, single-attempt transport for trusted provider-specific senders."""

import json
from http.client import HTTPSConnection
from typing import Any, Callable, Dict, Iterable, Optional
from urllib.parse import urlencode

from .contract import ConnectError, Operation
from .messaging import _allowlist, _invalid_constant, _matches, _message, _unique

_LIMIT = 65536


def token(value: str) -> str:
    """Require a nonempty ASCII credential without whitespace."""
    if not _matches(r"[!-~]{1,4096}", value):
        raise ConnectError("failed")
    return value


def accepted(message_id: Optional[str] = None) -> Dict[str, str]:
    receipt = {"status": "accepted"}
    if message_id is not None:
        if not _matches(r"[A-Za-z0-9_./:+@=-]{1,512}", message_id):
            raise ConnectError("failed")
        receipt["message_id"] = message_id
    return receipt


def sender(
    name: str,
    recipients: Iterable[str],
    pattern: str,
    deliver: Callable[[str, str, str], Dict[str, str]],
    credential: str,
) -> Operation:
    allowed = _allowlist(recipients, pattern, credential)

    def send(args: Dict[str, str], secret: Optional[str]) -> Dict[str, str]:
        recipient, text = _message(args, allowed)
        return deliver(recipient, text, token(secret or ""))

    return Operation(
        name + ".send",
        f"Send an approved {name} message.",
        ("recipient", "text"),
        send,
        credential=credential,
    )


def post(
    host: str,
    path: str,
    payload: Dict[str, Any],
    headers: Dict[str, str],
    *,
    status: int = 200,
    empty: bool = False,
    form: bool = False,
) -> Dict[str, Any]:
    """Post once to a provider selected by trusted code. No redirects or proxies."""
    try:
        body = (
            urlencode(payload) if form else json.dumps(payload, allow_nan=False)
        ).encode()
        mime = "application/x-www-form-urlencoded" if form else "application/json"
        connection = HTTPSConnection(host, timeout=10)
        try:
            connection.request(
                "POST", path, body=body, headers={**headers, "Content-Type": mime}
            )
            response = connection.getresponse()
            if response.status != status:
                raise ValueError
            raw = response.read(_LIMIT + 1)
            size = response.getheader("Content-Length")
            if len(raw) > _LIMIT or (size is not None and int(size) != len(raw)):
                raise ValueError
            if empty and not raw:
                return {}
            if (
                empty
                or response.getheader("Content-Type", "").split(";")[0].strip().lower()
                != "application/json"
            ):
                raise ValueError
            reply = json.loads(
                raw.decode(),
                object_pairs_hook=_unique,
                parse_constant=_invalid_constant,
            )
            if isinstance(reply, dict) and "error" not in reply:
                return reply
        finally:
            connection.close()
    except Exception:
        # Never expose request details in an exception chain.
        failure = ConnectError("failed")
    else:
        failure = ConnectError("failed")
    raise failure
