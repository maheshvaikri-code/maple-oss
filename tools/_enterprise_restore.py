"""Verify a disposable PostgreSQL 17 cold backup of synthetic MAPLE limits."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter_ns
from typing import Iterator

from maple.durable.db import Database

_SUPPORTED = os.name == "posix" and sys.version_info >= (3, 11)
_BYTE_LIMIT = 256 * 1024 * 1024
_ENTRY_LIMIT = 4096
_LIMITS = (("alpha", 7), ("beta", 11), ("gamma", 13))
_NEW = (("recovered", 17),)
_SOCKET = ".s.PGSQL.5432"


class _Mismatch(RuntimeError):
    """The candidate is different from the stopped source."""


def _manifest(root: Path) -> dict[Path, bytes]:
    entries: dict[Path, bytes] = {}
    remaining = _BYTE_LIMIT
    pending = [root]
    while pending:
        path = pending.pop()
        info = path.lstat()
        key = path.relative_to(root)
        if stat.S_ISDIR(info.st_mode):
            entries[key] = b""
            for child in path.iterdir():
                if len(entries) + len(pending) >= _ENTRY_LIMIT:
                    raise RuntimeError("entry limit exceeded")
                pending.append(child)
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            remaining -= info.st_size
            if remaining < 0:
                raise RuntimeError("byte limit exceeded")
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            entries[key] = digest.digest()
        else:
            raise RuntimeError("unsafe backup entry")
    return entries


def _copy(source: Path, destination: Path, expected: dict[Path, bytes]) -> None:
    if _manifest(source) != expected:
        raise _Mismatch("backup changed before copy")
    shutil.copytree(source, destination, symlinks=True)
    if _manifest(destination) != expected:
        raise _Mismatch("backup changed during copy")


def _command(*args: str) -> None:
    # pg_ctl and initdb find postgres next to their own executable.
    subprocess.run(
        args,
        env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
        check=True,
        timeout=40,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _initialize(source: Path) -> None:
    _command(
        "initdb",
        "-D",
        str(source),
        "-U",
        "owner",
        "-E",
        "UTF8",
        "--auth-local=trust",
        "--auth-host=reject",
        "-c",
        "listen_addresses=",
        "-c",
        "unix_socket_directories=.",
        "-c",
        "port=5432",
    )
    if (source / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("PostgreSQL 17 required")


def _offline(data: Path) -> None:
    if (data / "postmaster.pid").exists() or (data / _SOCKET).exists():
        raise RuntimeError("shutdown incomplete")


@contextmanager
def _server(data: Path) -> Iterator[Database]:
    ctl = ("pg_ctl", "-w", "-t", "30", "-D", str(data))
    _offline(data)
    log = data.with_suffix(".log")
    try:
        _command(*ctl, "-l", str(log), "start")
        db = Database("owner", "postgres", unix_sock=str(data / _SOCKET))
        with db._transaction() as cur:
            cur.execute(
                "SELECT current_setting('data_directory'), "
                "current_setting('listen_addresses'), pg_is_in_recovery()"
            )
            directory, listener, recovering = cur.fetchone()
            if not data.samefile(directory) or listener or recovering:
                raise RuntimeError("unexpected server")
        yield db
    finally:
        if (data / "postmaster.pid").exists():
            _command(*ctl, "-m", "fast", "stop")
    _offline(data)
    # LC_ALL=C and a separate private log per cluster make this check specific
    # to this startup. Absence of a socket alone would also allow a crash.
    if b"database system is shut down" not in log.read_bytes():
        raise RuntimeError("clean shutdown unconfirmed")


def _insert(db: Database, limits: tuple[tuple[str, int], ...]) -> None:
    with db._transaction() as cur:
        cur.executemany(
            "INSERT INTO maple_v1.capacity(workspace,max_active) VALUES (%s,%s)", limits
        )


def _verify(db: Database, expected: tuple[tuple[str, int], ...]) -> None:
    with db._transaction() as cur:
        cur.execute(
            "SELECT workspace,max_active FROM maple_v1.capacity ORDER BY workspace"
        )
        if tuple(map(tuple, cur.fetchall())) != expected:
            raise RuntimeError("capacity mismatch")


def exercise() -> dict[str, object]:
    """Return aggregate results only after shutdown and cleanup succeed."""
    if not _SUPPORTED:
        raise RuntimeError("requires POSIX and Python 3.11+")
    with tempfile.TemporaryDirectory(prefix="maple-cold-", dir="/tmp") as private:
        root = Path(private)
        source, backup, restored = root / "source", root / "backup", root / "restored"
        _initialize(source)
        with _server(source) as db:
            db.install()
            _insert(db, _LIMITS)
            _verify(db, _LIMITS)
        expected = _manifest(source)
        _copy(source, backup, expected)
        marker = backup / "unexpected"
        marker.touch()
        try:
            _copy(backup, root / "rejected", expected)
        except _Mismatch:
            marker.unlink()
        else:
            raise RuntimeError("accepted changed backup")

        start = perf_counter_ns()
        _copy(backup, restored, expected)
        with _server(restored) as recovered:
            _offline(source)
            _verify(recovered, _LIMITS)
            recovered.install()
            _insert(recovered, _NEW)
            _verify(recovered, _LIMITS + _NEW)
            elapsed = perf_counter_ns() - start
        _offline(source)
        if _manifest(source) != expected:
            raise RuntimeError("source changed")
    return {
        "recovered_rows": len(_LIMITS),
        "writes_verified": len(_NEW),
        "tamper_refusals": 1,
        "recovery_ns": elapsed,
    }


def main() -> int:
    """Run without accepting any database or filesystem arguments."""
    try:
        print(json.dumps(exercise(), sort_keys=True))
    except Exception:
        print("Recovery verification failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main() if len(sys.argv) == 1 else 2)
