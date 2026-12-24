# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Local POSIX custody for independent evidence. See docs/audit-archive.md."""

from __future__ import annotations

import hashlib
import os
import stat
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import audit
from .db import DurableError

__all__ = ["publish", "read_batch", "eligible"]


def _name(anchor: audit.Anchor) -> str:
    # The digest of the evidence must NOT distinguish competing versions.
    if (
        type(anchor) is not audit.Anchor
        or not audit._number(anchor.first)
        or not audit._number(anchor.last)
        or not 0 <= anchor.last - anchor.first < audit._MAX_EVENTS
    ):
        raise DurableError("INVALID_AUDIT")
    header = audit._header(anchor.workspace, anchor.cutover)
    key = f"{header},{anchor.first},{anchor.last}".encode("ascii")
    return hashlib.sha256(key).hexdigest() + ".audit"


@contextmanager
def _directory(path: Path) -> Iterator[int]:
    if (
        os.name != "posix"
        or not isinstance(path, Path)
        or path.anchor != "/"
        or len(path.parts) < 2
        or ".." in path.parts
        or "\x00" in str(path)
    ):
        raise DurableError("UNSAFE_ARCHIVE")
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    try:
        fd = os.open("/", flags)
        try:
            for part in path.parts[1:]:
                old, fd = fd, os.open(part, flags, dir_fd=fd)
                os.close(old)
            info = os.fstat(fd)
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise DurableError("UNSAFE_ARCHIVE")
            yield fd
        finally:
            os.close(fd)
    except OSError as exc:
        raise DurableError("ARCHIVE_IO") from exc


def _read(fd: int, name: str, anchor: audit.Anchor) -> bytes:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        if not stat.S_ISREG(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
            raise DurableError("UNSAFE_ARCHIVE")
        source = os.open(name, flags, dir_fd=fd)
    except FileNotFoundError as exc:
        raise DurableError("ARCHIVE_MISSING") from exc
    with os.fdopen(source, "rb") as stream:
        info = os.fstat(source)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
        ):
            raise DurableError("UNSAFE_ARCHIVE")
        data = stream.read(audit._MAX_BYTES + 1)
    audit.verify(data, anchor)
    return data


def read_batch(directory: Path, anchor: audit.Anchor) -> bytes:
    """Read one bounded batch and verify it against an independent pin."""
    name = _name(anchor)
    with _directory(directory) as fd:
        try:
            os.stat(name + ".pending", dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            return _read(fd, name, anchor)
        raise DurableError("ARCHIVE_PENDING")


def publish(
    directory: Path,
    data: bytes,
    anchor: audit.Anchor,
    *,
    now: int,
    retention_seconds: int,
    held: bool,
) -> None:
    """Copy eligible evidence without replacement and verify the durable copy."""
    if not audit.archive_eligible(
        data, anchor, now=now, retention_seconds=retention_seconds, held=held
    ):
        raise DurableError("ARCHIVE_INELIGIBLE")
    name = _name(anchor)
    pending = name + ".pending"
    with _directory(directory) as fd:
        try:
            target = os.open(
                pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=fd
            )
        except FileExistsError as exc:
            raise DurableError("ARCHIVE_PENDING") from exc
        try:
            with os.fdopen(target, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(target)
            try:
                os.link(
                    pending, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False
                )
            except FileExistsError:
                # An existing batch is a successful retry only after readback.
                _read(fd, name, anchor)
        finally:
            os.unlink(pending, dir_fd=fd)
        os.fsync(fd)
        _read(fd, name, anchor)


def eligible(
    directory: Path,
    anchor: audit.Anchor,
    *,
    now: int,
    retention_seconds: int,
    held: bool,
) -> bool:
    """Recheck storage and current policy. Never grants permission to purge."""
    return audit.archive_eligible(
        read_batch(directory, anchor),
        anchor,
        now=now,
        retention_seconds=retention_seconds,
        held=held,
    )
