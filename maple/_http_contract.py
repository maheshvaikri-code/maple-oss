# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# MAPLE - Multi Agent Protocol Language Engine.
# Created by: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri).
"""Shared framing and decoding for size-limited HTTP JSON requests."""

from __future__ import annotations

import json
import math
import re
from email.message import Message
from socket import SHUT_WR, socket
from time import monotonic
from typing import Any

_JSON_MEDIA = re.compile(
    r'application/json(?:[ \t]*;[ \t]*charset=(?:utf-8|"utf-8"))?[ \t]*',
    re.ASCII | re.IGNORECASE,
)
_FIELD_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_CONTROL = re.compile(r"[\x00-\x08\x0a-\x1f\x7f]")


class InvalidMedia(ValueError):
    """The request has no single supported JSON media type."""


def json_length(
    headers: Message,
    *,
    digits: int = 12,
    exact_media: bool = False,
    allow_empty: bool = False,
) -> int:
    """Validate request headers. The host must bound the read and verify its size."""
    # Read raw values so email policies cannot normalize invalid HTTP syntax.
    fields = list(headers.raw_items())
    media = [value for name, value in fields if name.lower() == "content-type"]
    lengths = [value for name, value in fields if name.lower() == "content-length"]
    empty = allow_empty and lengths in ([], ["0"])
    if media or not empty:
        if len(media) != 1 or not _JSON_MEDIA.fullmatch(media[0]):
            raise InvalidMedia("application/json required")
        if exact_media and media[0] != "application/json":
            raise InvalidMedia("literal application/json required")
    if headers.defects or any(
        not _FIELD_NAME.fullmatch(name) or _CONTROL.search(value)
        for name, value in fields
    ):
        raise ValueError("malformed request headers")
    if any(
        name in headers for name in ("Content-Encoding", "Transfer-Encoding", "Expect")
    ):
        raise ValueError("unsupported request framing")
    if empty:
        return 0
    if len(lengths) != 1:
        raise ValueError("single content length required")
    length = lengths[0]
    if len(length) > digits or not length.isascii() or not length.isdecimal():
        raise ValueError("invalid content length")
    return int(length)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate object key")
    return result


def _check(value: Any, remaining: int) -> None:
    if remaining < 0:
        raise ValueError("excessive nesting")
    if isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            _check(item, remaining - 1)
    elif isinstance(value, list):
        for item in value:
            _check(item, remaining - 1)
    elif isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("non-finite number")


def decode_object(data: bytes, *, max_depth: int = 64) -> dict[str, Any]:
    """Decode one bounded UTF-8 JSON object, counting its root at depth zero."""
    try:
        body = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(body, dict):
            raise ValueError("object required")
        _check(body, max_depth)
        return body
    except (ValueError, RecursionError) as exc:
        raise ValueError("invalid JSON object") from exc


def finish_rejection(peer: socket) -> None:
    """Finish a one-shot error response before discarding in-flight body bytes.

    Closing with unread input can reset the connection on Windows. Send EOF
    first so a client waiting for the reply can close its end. Never parse
    rejected input or trust its framing. Limit work even on a busy socket.
    """
    try:
        peer.shutdown(SHUT_WR)
        started = monotonic()
        for _ in range(8):
            remaining = 0.2 - (monotonic() - started)
            if remaining <= 0:
                break
            peer.settimeout(remaining)
            if not peer.recv(8192):
                break
    except OSError:
        # Disconnects and timeouts are terminal. The server closes the socket.
        return
