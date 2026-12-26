# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Authenticated offline Observe v1 exchange. Payloads are not encrypted.

Bind a unique random 32-byte key to each authorized tenant and producer.
Choose those credentials independently of the incoming data.
"""

from __future__ import annotations

import hmac
import json
from typing import Iterable, List

from .contract import Event, _identifier
from .ledger import _MAX_BATCH, Ledger

__all__ = ["sign", "ingest"]

_HEADER = b"MAPLE-OBSERVE-1\n"
_MAX_BYTES = 2 * 1024 * 1024


def _mac(key: bytes, body: bytes) -> bytes:
    if type(key) is not bytes or len(key) != 32:
        raise ValueError("expected a 32-byte Observe key")
    return hmac.new(key, _HEADER + body, "sha256").hexdigest().encode("ascii")


def _canonical(events: List[Event]) -> bytes:
    if not 1 <= len(events) <= _MAX_BATCH:
        raise ValueError("invalid Observe batch count")
    if len({(e.tenant, e.producer) for e in events}) != 1:
        raise ValueError("mixed Observe origins")
    if len({e.event_id for e in events}) != len(events):
        raise ValueError("duplicate Observe event")
    return json.dumps(
        [e.to_dict() for e in events],
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def sign(events: Iterable[Event], key: bytes) -> bytes:
    """Sign 1..1000 distinct events from one origin. Errors raise ValueError."""
    batch: List[Event] = []
    for event in events:
        if type(event) is not Event or len(batch) >= _MAX_BATCH:
            raise ValueError("invalid Observe batch")
        batch.append(Event.from_dict(event.to_dict()))
    body = _canonical(batch)
    wire = _HEADER + _mac(key, body) + b"\n" + body
    if len(wire) > _MAX_BYTES:
        raise ValueError("Observe batch exceeds 2 MiB")
    return wire


def _integer(text: str) -> int:
    if len(text) > 19:
        raise ValueError("oversized Observe integer")
    return int(text)


def ingest(ledger: Ledger, data: bytes, *, producer: str, key: bytes) -> int:
    """Verify up to 2 MiB and atomically insert new events (zero on replay).

    Invalid data, wrong origin and conflicting replays raise ValueError.
    """
    _identifier(producer)
    if (
        type(data) is not bytes
        or len(data) > _MAX_BYTES
        or not data.startswith(_HEADER)
    ):
        raise ValueError("invalid Observe envelope")
    signature, separator, body = data[len(_HEADER) :].partition(b"\n")
    if not separator or not hmac.compare_digest(_mac(key, body), signature):
        raise ValueError("Observe authentication failed")

    # v1 strings cannot contain brackets. Bound nesting before JSON decoding.
    if body.count(b"[") != 1 or body.count(b"{") > _MAX_BATCH:
        raise ValueError("invalid Observe batch shape")
    try:
        rows = json.loads(body.decode("utf-8"), parse_int=_integer)
    except (ValueError, RecursionError):
        raise ValueError("invalid Observe JSON") from None
    if type(rows) is not list or not 1 <= len(rows) <= _MAX_BATCH:
        raise ValueError("invalid Observe batch count")
    events = [Event.from_dict(row) for row in rows]
    # Re-encoding also rejects duplicate object keys and omitted defaults.
    if _canonical(events) != body:
        raise ValueError("noncanonical Observe batch")
    if events[0].tenant != ledger.tenant or events[0].producer != producer:
        raise ValueError("unauthorized Observe origin")
    return ledger.append(events)
