"""Witnessed snapshots for Studio journals in trusted owner-only directories."""

from __future__ import annotations

import hashlib
import os
import sqlite3
import tempfile
import time
from contextlib import closing, contextmanager
from copy import copy
from pathlib import Path
from typing import BinaryIO, Iterator

from tools._studio_control_metrics import _timestamp as point_time
from tools._studio_control_store import _MINUTE, _MUTE, Store, _private, _timestamp

# 8 clusters x 1440 points x 4096 bytes plus SQLite pages and indexes.
_MAX_BYTES = 128 * 1024**2
_SIDECARS = ("-journal", "-shm", "-wal")


def _standalone(path: Path) -> None:
    if any(os.path.lexists(str(path) + suffix) for suffix in _SIDECARS):
        raise ValueError("Expected a standalone Studio journal")


@contextmanager
def _stage(store: Store, target: Path) -> Iterator[Store]:
    """Publish a fully closed file by exclusive link on the same filesystem."""
    try:
        target = target.absolute()
        _private(target.parent, directory=True)
        if os.path.lexists(target) or target.name.lower().endswith(_SIDECARS):
            raise ValueError("Choose an unused Studio journal path")
        with tempfile.TemporaryDirectory(dir=target.parent) as folder:
            staged = copy(store)
            staged.path = Path(folder) / "journal"
            staged.path.touch(mode=0o600, exist_ok=False)
            yield staged
            _standalone(staged.path)
            _standalone(target)
            with staged.path.open("rb") as file:
                os.fsync(file.fileno())
            os.link(staged.path, target)
            staged.path.unlink()
            staged.path = target
    except (OSError, sqlite3.Error, OverflowError) as exc:
        raise ValueError("Cannot publish private Studio journal") from exc


def _validate(staged: Store) -> int:
    # Zero keeps the original clock, so expired/corrupt rows cannot be pruned
    # before checking the saved state. Store verifies schema, binding and history.
    with staged._transaction(0) as (db, clock):
        if (
            db.execute("PRAGMA integrity_check(1)").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone() is not None
        ):
            raise ValueError("Corrupt Studio journal")
    snapshot = staged.read(0)
    for row in snapshot["clusters"]:
        for point in row["points"]:
            if point_time(point) // _MINUTE <= clock // _MINUTE - 1440:
                raise ValueError("Expired Studio observation")
    return clock


def _digest(path: Path, destination: BinaryIO | None = None) -> str:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            size += len(chunk)
            if size > _MAX_BYTES:
                raise ValueError("Oversized Studio backup")
            digest.update(chunk)
            if destination is not None:
                destination.write(chunk)
    return digest.hexdigest()


def backup(store: Store, target: Path) -> str:
    """Snapshot committed data only. Keep the returned SHA256 independently."""
    deadline = time.monotonic() + 10

    def progress(status: int, remaining: int, total: int) -> None:
        if time.monotonic() > deadline:
            raise ValueError("Studio backup timed out")

    with _stage(store, target) as staged:
        _private(store.path.parent, directory=True)
        _private(store.path)
        for suffix in _SIDECARS:
            try:
                _private(Path(str(store.path) + suffix))
            except FileNotFoundError:
                pass
        with closing(
            sqlite3.connect(store.path.as_uri() + "?mode=ro", uri=True)
        ) as source, closing(sqlite3.connect(staged.path)) as dest:
            source.execute("PRAGMA trusted_schema=OFF")
            source.execute("BEGIN")
            pages = source.execute("PRAGMA page_count").fetchone()[0]
            if pages * source.execute("PRAGMA page_size").fetchone()[0] > _MAX_BYTES:
                raise ValueError("Oversized Studio journal")
            source.backup(dest, pages=256, progress=progress)
        _validate(staged)
        witness = _digest(staged.path)
    return witness


def restore(store: Store, backup: Path, target: Path, witness: str, now: int) -> Store:
    """Use only the supplied Store's binding. Revoke all pauses and proposals."""
    if not _timestamp(now, 253402300799999 - _MUTE):
        raise ValueError("Invalid recovery clock")
    with _stage(store, target) as staged:
        _private(backup.parent, directory=True)
        _private(backup)
        _standalone(backup)
        with staged.path.open("wb") as dest:
            actual = _digest(backup, dest)
        if actual != witness:
            raise ValueError("Studio backup witness mismatch")
        if _validate(staged) > now:
            raise ValueError("Studio backup is in the future")
        with staged._transaction(0) as (db, _):
            db.execute("DELETE FROM pending")
            db.execute("UPDATE clusters SET muted=0")
        staged.read(now)
    return staged
