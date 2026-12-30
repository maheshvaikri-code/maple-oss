"""Single-owner local snapshot. Workspace serializes all access (ADR 260)."""

import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any

from maple._http_contract import decode_object

_FILE = "workspace.json"
_TEMP = ".workspace.tmp"
_LIMIT = 8 * 1024 * 1024


def _private(info: os.stat_result, mode: int) -> None:
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != mode:
        raise OSError("unsafe workspace permissions")
    if mode == 0o600 and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
        raise OSError("unsafe workspace file")


class Store:
    """Hold a nonblocking directory lock until close, including across renames."""

    def __init__(self, directory: Path) -> None:
        if os.name != "posix":
            raise OSError("persistent workspace requires POSIX")
        import fcntl

        self.fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._current = self._read()
        except OSError:
            self.close()
            raise

    def close(self) -> None:
        if self.fd >= 0:
            fd, self.fd = self.fd, -1
            os.close(fd)

    def _read(self) -> bytes | None:
        _private(os.fstat(self.fd), 0o700)
        names = set(os.listdir(self.fd))
        if names - {_FILE, _TEMP}:
            raise OSError("expected a dedicated workspace directory")
        for name in names:
            _private(os.stat(name, dir_fd=self.fd, follow_symlinks=False), 0o600)
        if _FILE not in names:
            return None
        fd = os.open(_FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self.fd)
        with os.fdopen(fd, "rb") as stream:
            _private(os.fstat(fd), 0o600)
            data = stream.read(_LIMIT + 1)
            if len(data) > _LIMIT:
                raise OSError("workspace too large")
            return data

    def load(self) -> dict[str, Any]:
        if self._current is None:
            return {}
        envelope = decode_object(self._current, max_depth=6)
        threads = envelope.get("threads")
        if not isinstance(threads, dict) or self._current != _encode(threads):
            raise ValueError("corrupt workspace")
        return threads

    def check(self) -> None:
        if self.fd < 0 or self._read() != self._current:
            raise OSError("workspace changed or closed")

    def save(self, threads: dict[str, Any]) -> None:
        data = _encode(threads)
        if len(data) > _LIMIT:
            raise OSError("workspace too large")
        # Reuse the reserved private staging file after an interrupted write.
        flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(_TEMP, flags, 0o600, dir_fd=self.fd)
        with os.fdopen(fd, "wb") as stream:
            _private(os.fstat(fd), 0o600)
            stream.truncate(0)
            stream.write(data)
            stream.flush()
            os.fsync(fd)
        os.replace(_TEMP, _FILE, src_dir_fd=self.fd, dst_dir_fd=self.fd)
        os.fsync(self.fd)
        self._current = data


def _encode(threads: dict[str, Any]) -> bytes:
    # Detect accidental corruption, including mutations that remain valid JSON.
    digest = hashlib.sha256(json.dumps(threads).encode()).hexdigest()
    return json.dumps({"version": 1, "threads": threads, "sha256": digest}).encode()
