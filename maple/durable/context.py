# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in conversation and fact snapshots in a trusted coordination workspace."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .coordination import Coordination, Entry
from .db import DurableError, invalid_text

__all__ = ["SharedContext"]

_MAX_TURNS = 128
_MAX_TEXT_BYTES = 8192


def _identifier(value: str) -> str:
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", value):
        raise DurableError("INVALID_IDENTIFIER")
    return value


def _turn(turn_id: str, role: str, text: str) -> dict[str, str]:
    if (
        type(role) is not str
        or role not in ("user", "assistant")
        or type(text) is not str
        or len(text) > _MAX_TEXT_BYTES
        or not text.strip()
        or invalid_text(text)
        or len(text.encode()) > _MAX_TEXT_BYTES
    ):
        raise DurableError("INVALID_TURN")
    return {"turn_id": _identifier(turn_id), "role": role, "text": text}


def _turns(entry: Entry) -> list[dict[str, str]]:
    # Other coordination clients can write arbitrary JSON to the same key.
    rows = entry.value
    if not isinstance(rows, list) or not 1 <= len(rows) == entry.version <= _MAX_TURNS:
        raise DurableError("INVALID_CONTEXT")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or row.keys() != {"turn_id", "role", "text"}:
            raise DurableError("INVALID_CONTEXT")
        try:
            _turn(row["turn_id"], row["role"], row["text"])
        except DurableError as exc:
            raise DurableError("INVALID_CONTEXT") from exc
        if row["turn_id"] in seen:
            raise DurableError("INVALID_CONTEXT")
        seen.add(row["turn_id"])
    return rows


@dataclass(frozen=True)
class SharedContext:
    """Thread-safe session with one transcript and independently versioned facts."""

    coordination: Coordination
    name: str

    def __post_init__(self) -> None:
        _identifier(self.name)

    @property
    def _key(self) -> str:
        return f"ctx1:{self.name}:turns"

    def read(self) -> Entry | None:
        """Return the latest ordered transcript, or None before the first turn."""
        entry = self.coordination.read(self._key)
        if entry is not None:
            _turns(entry)
        return entry

    def append(self, turn_id: str, role: str, text: str, *, expected: int) -> Entry:
        """Append at the observed version or return the latest snapshot on replay."""
        if type(expected) is not int or not 0 <= expected < 2**63:
            raise DurableError("INVALID_VERSION")
        turn = _turn(turn_id, role, text)
        current = self.coordination.read(self._key)
        rows = _turns(current) if current is not None else []
        if current is not None and _replayed(rows, turn):
            return current
        if expected != len(rows):
            raise DurableError("STALE_VERSION")
        if len(rows) == _MAX_TURNS:
            raise DurableError("CONTEXT_FULL")
        try:
            return self.coordination.write(self._key, [*rows, turn], expected=expected)
        except DurableError as exc:
            if exc.code == "INVALID_JSON":
                # Validated turns contain only strings. Escaping can exceed 64 KiB.
                raise DurableError("CONTEXT_FULL") from exc
            if exc.code == "STALE_VERSION":
                winner = self.coordination.read(self._key)
                if winner is not None and _replayed(_turns(winner), turn):
                    return winner
            raise

    def remember(self, key: str, value: object, *, expected: int) -> Entry:
        """Compare and swap one JSON fact. Zero requires an unused key."""
        return self.coordination.write(
            f"ctx1:{self.name}:fact:{_identifier(key)}", value, expected=expected
        )

    def recall(self, key: str) -> Entry | None:
        """Return a detached snapshot of one fact, or None if absent."""
        return self.coordination.read(f"ctx1:{self.name}:fact:{_identifier(key)}")


def _replayed(rows: list[dict[str, str]], turn: dict[str, str]) -> bool:
    for row in rows:
        if row["turn_id"] == turn["turn_id"]:
            if row != turn:
                raise DurableError("TURN_CONFLICT")
            return True
    return False
