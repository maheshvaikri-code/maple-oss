"""Write-only evidence for the trusted, disposable two-role Studio lab."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import stat
from pathlib import Path

from tools._studio_leases import _private


class Receipts:
    def __init__(self, root: Path, scope: tuple[str, str]) -> None:
        if os.name != "posix":
            raise ValueError("Review receipts require POSIX permissions")
        self._root = root
        self._identity = _private(root, directory=True)
        self._scope = hashlib.sha256(
            json.dumps(scope, separators=(",", ":")).encode()
        ).hexdigest()

    def record(
        self, digest: str, policy: str, action: str, role: str, decided: str
    ) -> None:
        data = json.dumps(
            dict(
                schema="maple.studio.receipt/1",
                scope=self._scope,
                sha256=digest,
                policy=policy,
                action=action,
                role=role,
                decided=decided,
            )
        ).encode()
        directory = os.open(self._root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            self._check(directory)
            _publish(directory, data)
            os.fsync(directory)
            self._check(directory)
        finally:
            os.close(directory)

    def _check(self, directory: int) -> None:
        info = os.fstat(directory)
        if (
            info.st_uid != os.geteuid()
            or info.st_mode != stat.S_IFDIR | 0o700
            or not os.path.samestat(info, self._identity)
            or not os.path.samestat(info, _private(self._root, directory=True))
        ):
            raise ValueError("Review receipt directory changed")


def _publish(directory: int, data: bytes) -> None:
    name = secrets.token_hex(16)
    staging = f".{name}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    fd = os.open(staging, flags, 0o600, dir_fd=directory)
    try:
        try:
            info = os.fstat(fd)
            if (
                info.st_uid != os.geteuid()
                or info.st_mode != stat.S_IFREG | 0o600
                or info.st_nlink != 1
            ):
                raise ValueError("Expected private review receipt")
            if os.write(fd, data) != len(data):
                raise OSError("Incomplete review receipt")
            os.fsync(fd)
        finally:
            os.close(fd)
        # A hard link publishes the complete file without replacing earlier evidence.
        os.link(
            staging,
            f"{name}.json",
            src_dir_fd=directory,
            dst_dir_fd=directory,
            follow_symlinks=False,
        )
    finally:
        os.unlink(staging, dir_fd=directory)
