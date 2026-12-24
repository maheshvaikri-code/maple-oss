# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Plain JSON, logical addresses and immutable context packets for mailbox 0.1."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

ADDRESS_SEPARATOR = "#"
PACKET_LIMIT = 65536
_MAX_DEPTH = 16
_MAX_INTEGER = 2**53 - 1
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_PACKET_FIELDS = {
    "objective",
    "instructions",
    "constraints",
    "data",
    "references",
    "expectedOutput",
}


class MailboxError(ValueError):
    """A stable protocol error with no input data in its message."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def normalize_domain(value: str) -> str:
    """Validate revision 3 ASCII domain syntax before folding case."""
    if type(value) is not str or len(value) > 253 or not value.isascii():
        raise MailboxError("INVALID_ADDRESS")
    domain = value.lower()
    if "." not in domain or not all(
        _LABEL.fullmatch(part) for part in domain.split(".")
    ):
        raise MailboxError("INVALID_ADDRESS")
    return domain


@dataclass(frozen=True)
class AgentAddress:
    """A normalized logical mailbox address, independent of transport identity."""

    name: str
    domain: str

    def __post_init__(self) -> None:
        if type(self.name) is not str or not re.fullmatch(
            r"[a-z][a-z0-9._-]{0,47}", self.name
        ):
            raise MailboxError("INVALID_ADDRESS")
        object.__setattr__(self, "domain", normalize_domain(self.domain))

    @classmethod
    def parse(cls, value: str) -> AgentAddress:
        """Parse display text without URL decoding."""
        if type(value) is not str or value.count(ADDRESS_SEPARATOR) != 1:
            raise MailboxError("INVALID_ADDRESS")
        name, domain = value.split(ADDRESS_SEPARATOR)
        return cls(name, domain)

    def __str__(self) -> str:
        return self.name + ADDRESS_SEPARATOR + self.domain

    def url_component(self) -> str:
        """Render the address as a single URL component."""
        return quote(str(self), safe="")

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> AgentAddress:
        """Read exactly a structured name and domain pair."""
        if type(value) is not dict or value.keys() != {"name", "domain"}:
            raise MailboxError("INVALID_ADDRESS")
        return cls(value["name"], value["domain"])

    def to_dict(self) -> dict[str, str]:
        """Return the canonical wire representation."""
        return {"name": self.name, "domain": self.domain}


def _check_json(value: Any, depth: int = 0) -> None:
    # Exact types prevent coercions such as int keys to strings and tuples to arrays.
    if value is None or type(value) is bool:
        return
    if type(value) is str:
        value.encode("utf-8")
        return
    if type(value) is int and abs(value) <= _MAX_INTEGER:
        return
    if type(value) is float and math.isfinite(value):
        return
    if depth >= _MAX_DEPTH:
        raise MailboxError("INVALID_JSON")
    if type(value) is list:
        for item in value:
            _check_json(item, depth + 1)
    elif type(value) is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise MailboxError("INVALID_JSON")
            key.encode("utf-8")
            _check_json(item, depth + 1)
    else:
        raise MailboxError("INVALID_JSON")


def encode_json(value: Any) -> bytes:
    """Encode plain JSON compactly with sorted keys and literal UTF-8."""
    try:
        _check_json(value)
        return json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except UnicodeError as exc:
        raise MailboxError("INVALID_JSON") from exc


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise MailboxError("INVALID_JSON")
    return result


def _parse_integer(text: str) -> int:
    # Bound work before int conversion even on older Python releases.
    if len(text) > 17:
        raise MailboxError("INVALID_JSON")
    return int(text)


def decode_json(raw: bytes | str, limit: int) -> Any:
    """Reject excessive wire bytes, duplicate keys and invalid plain JSON."""
    if type(raw) not in (bytes, str) or type(limit) is not int or limit < 0:
        raise MailboxError("INVALID_JSON")
    try:
        if len(raw) > limit or (
            isinstance(raw, str) and len(raw.encode("utf-8")) > limit
        ):
            raise MailboxError("TOO_LARGE")
        text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        value = json.loads(
            text, object_pairs_hook=_unique_object, parse_int=_parse_integer
        )
        _check_json(value)
        return value
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise MailboxError("INVALID_JSON") from exc


def check_private_fields(value: object) -> None:
    if isinstance(value, list):
        for item in value:
            check_private_fields(item)
    if isinstance(value, dict):
        for key, item in value.items():
            if key.lower().replace("_", "").replace("-", "") in (
                "note",
                "notes",
                "privatenote",
                "privatenotes",
            ):
                raise MailboxError("INVALID_PAYLOAD")
            check_private_fields(item)


def _nonblank(value: Any) -> bool:
    return type(value) is str and bool(value.strip())


def _validate_fields(fields: dict[str, Any]) -> None:
    if fields.keys() - _PACKET_FIELDS:
        raise MailboxError("INVALID_PACKET")
    for key, kind in (
        ("objective", str),
        ("instructions", list),
        ("constraints", dict),
        ("references", list),
        ("expectedOutput", dict),
    ):
        if key in fields and type(fields[key]) is not kind:
            raise MailboxError("INVALID_PACKET")
    if any(type(item) is not str for item in fields.get("instructions", [])):
        raise MailboxError("INVALID_PACKET")
    for ref in fields.get("references", []):
        if type(ref) is not dict or not _nonblank(ref.get("uri")):
            raise MailboxError("INVALID_PACKET")


@dataclass(frozen=True, init=False)
class ContextPacket:
    """A versioned snapshot. Reference descriptors convey no authority."""

    context_id: str
    version: int
    _encoded: bytes = field(repr=False)

    def __init__(self, context_id: str, version: int, **fields: Any) -> None:
        if not _nonblank(context_id) or type(version) is not int or version < 1:
            raise MailboxError("INVALID_PACKET")
        _validate_fields(fields)
        encoded = encode_json({"contextId": context_id, "version": version, **fields})
        if len(encoded) > PACKET_LIMIT:
            raise MailboxError("PACKET_TOO_LARGE")
        check_private_fields(fields)
        object.__setattr__(self, "context_id", context_id)
        object.__setattr__(self, "version", version)
        object.__setattr__(self, "_encoded", encoded)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> ContextPacket:
        """Validate a wire packet, including all reference bytes."""
        if type(value) is not dict or value.keys() - _PACKET_FIELDS - {
            "contextId",
            "version",
        }:
            raise MailboxError("INVALID_PACKET")
        fields = value.copy()
        return cls(fields.pop("contextId", None), fields.pop("version", None), **fields)

    def to_dict(self) -> dict[str, Any]:
        """Return a fresh wire object with no shared mutable state."""
        result: dict[str, Any] = json.loads(self._encoded)
        return result
