# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Shared weighted admission for trusted, opaque host-selected identities."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from abc import ABC, abstractmethod
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep, time

from maple._sqlite_schema import schema

__all__ = ["Quota", "QuotaError"]

_LABEL = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
_CAPACITY = 65536
_MAX_SCOPES = 16
_BUSY_SECONDS = 1.0


class QuotaError(RuntimeError):
    """The quota cannot be established safely. Do not dispatch the call."""


def _positive(value: int) -> bool:
    return type(value) is int and 0 < value < 2**31


def _label(value: str) -> bool:
    return type(value) is str and _LABEL.fullmatch(value) is not None


def _private(path: Path, directory: bool = False) -> os.stat_result:
    info = path.lstat()
    if directory:
        valid = stat.S_ISDIR(info.st_mode)
    else:
        valid = stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    if os.name == "posix":
        valid = valid and info.st_uid == os.geteuid()
        valid = valid and not info.st_mode & 0o077
    if not valid:
        raise QuotaError("quota storage must be private")
    return info


_DDL = (
    """CREATE TABLE state (
                    id INTEGER PRIMARY KEY CHECK(id = 1),
                    policy TEXT NOT NULL,
                    last_seen INTEGER NOT NULL CHECK(last_seen >= 0),
                    entries INTEGER NOT NULL CHECK(entries >= 0))""",
    """CREATE TABLE usage (
                    scope TEXT NOT NULL, label TEXT NOT NULL,
                    spent INTEGER NOT NULL CHECK(spent > 0),
                    PRIMARY KEY(scope, label)) WITHOUT ROWID""",
)


def _initialize(path: Path, policy: str) -> None:
    # Publish only a complete database, without replacing a concurrent winner.
    with TemporaryDirectory(dir=path.parent) as temp:
        source = Path(temp) / "budget"
        source.touch(mode=0o600)
        with closing(sqlite3.connect(source)) as db, db:
            db.execute(_DDL[0])
            db.execute(_DDL[1])
            db.execute("INSERT INTO state VALUES (1, ?, 0, 0)", (policy,))
        try:
            os.link(source, path)
        except FileExistsError:
            return
        source.unlink()


class Budget(ABC):
    """Validate the same weighted request for either authority."""

    def __init__(self, limits: dict[str, int], window_seconds: int) -> None:
        if (
            type(limits) is not dict
            or not 1 <= len(limits) <= _MAX_SCOPES
            or not _positive(window_seconds)
            or not all(_label(k) and _positive(v) for k, v in limits.items())
        ):
            raise ValueError("invalid quota configuration")
        self._limits = limits.copy()
        self._window = window_seconds
        policy = [1, window_seconds, self._limits]
        self._policy = json.dumps(policy, sort_keys=True)

    @property
    def limits(self) -> dict[str, int]:
        """Return a detached copy for host configuration checks."""
        return self._limits.copy()

    def consume(self, scopes: dict[str, str], cost: int = 1) -> int:
        """Charge all scopes or none. Return zero or seconds to next window.

        Names and values allow 1–128 ASCII letters, digits and _.:- characters.
        Capacity exhaustion denies new labels until the window rolls over.
        """
        if type(scopes) is not dict or len(scopes) != len(self._limits):
            raise ValueError("expected all configured quota scopes")
        labels = scopes.copy()
        if (
            not _positive(cost)
            or not all(_label(name) for name in labels)
            or labels.keys() != self._limits.keys()
            or not all(_label(value) for value in labels.values())
        ):
            raise ValueError("invalid quota cost or scopes")
        return self._transaction(labels, cost)

    @abstractmethod
    def _transaction(self, scopes: dict[str, str], cost: int) -> int:
        """Charge atomically against the authority clock."""


class Quota(Budget):
    """Thread/process-safe fixed windows aligned to Unix epoch seconds.

    Use a dedicated file in an existing private directory on a trusted local
    filesystem. Hosts must enforce equivalent ACLs on non-POSIX platforms.
    Keep this file across restarts. A missing path at startup means a new
    deployment. Configure 1–16 scopes with positive signed 32-bit budgets.
    """

    def __init__(
        self, path: Path, limits: dict[str, int], window_seconds: int = 60
    ) -> None:
        super().__init__(limits, window_seconds)
        if not isinstance(path, Path):
            raise ValueError("invalid quota path")
        try:
            self._path = path.absolute()
            _private(self._path.parent, directory=True)
            if not self._path.exists():
                _initialize(self._path, self._policy)
            # A simultaneous creator may still be unlinking its staging file.
            deadline = monotonic() + _BUSY_SECONDS
            while self._path.lstat().st_nlink == 2 and monotonic() < deadline:
                sleep(0.001)
            self._identity = _private(self._path)
            self._transaction({}, 0)
        except (OSError, sqlite3.Error, ValueError) as exc:
            raise QuotaError("quota initialization failed") from exc

    def _transaction(self, scopes: dict[str, str], cost: int) -> int:
        try:
            _private(self._path.parent, directory=True)
            if not os.path.samestat(self._identity, _private(self._path)):
                raise QuotaError("quota storage replaced")
            uri = self._path.as_uri() + "?mode=rw"
            with closing(
                sqlite3.connect(uri, timeout=_BUSY_SECONDS, uri=True)
            ) as db, db:
                db.execute("BEGIN IMMEDIATE")
                schema(db, *_DDL)
                return self._charge(db, scopes, cost)
        except (OSError, sqlite3.Error, OverflowError, ValueError) as exc:
            raise QuotaError("quota storage unavailable") from exc

    def _charge(
        self,
        db: sqlite3.Connection,
        scopes: dict[str, str],
        cost: int,
    ) -> int:
        state = db.execute(
            "SELECT policy, last_seen, entries FROM state WHERE id = 1"
        ).fetchone()
        if not state or state[0] != self._policy:
            raise QuotaError("quota policy mismatch")
        _, previous, entries = state
        now = int(time())
        if type(previous) is not int or now < previous:
            raise QuotaError("unsafe quota clock")
        if type(entries) is not int or not 0 <= entries <= _CAPACITY:
            raise QuotaError("invalid quota cardinality")
        if now // self._window != previous // self._window:
            if db.execute("DELETE FROM usage").rowcount != entries:
                raise QuotaError("incomplete quota rollover")
            entries = 0
        # Advance the clock even on denial so rollback cannot reopen a window.
        if now != previous:
            updated = db.execute(
                "UPDATE state SET last_seen = ?, entries = ?",
                (now, entries),
            )
            if updated.rowcount != 1:
                raise QuotaError("incomplete clock update")

        charges = []
        for name, label in scopes.items():
            row = db.execute(
                "SELECT spent FROM usage WHERE scope = ? AND label = ?",
                (name, label),
            ).fetchone()
            spent = row[0] if row else 0
            if type(spent) is not int or spent < 0:
                raise QuotaError("invalid quota balance")
            if not row:
                entries += 1
            if entries > _CAPACITY or spent + cost > self._limits[name]:
                return self._window - now % self._window
            charges.append((name, label, spent + cost))
        if charges:
            written = db.executemany(
                "INSERT OR REPLACE INTO usage VALUES (?, ?, ?)",
                charges,
            )
            if written.rowcount != len(charges):
                raise QuotaError("incomplete quota write")
            if db.execute("UPDATE state SET entries = ?", (entries,)).rowcount != 1:
                raise QuotaError("incomplete cardinality update")
        return 0
