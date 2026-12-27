"""Single-use supervised handoff on a trusted local POSIX witness (ADR 242)."""

from __future__ import annotations

import os
import re
import stat
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator

if os.name == "posix":
    import fcntl


def _record(fd: int, event: str) -> None:
    line = (event + "\n").encode("ascii")
    if os.write(fd, line) != len(line):
        raise OSError("Incomplete witness record")
    os.fsync(fd)


@contextmanager
def _claim(root: Path, exercise: str) -> Iterator[int]:
    try:
        if root.resolve(strict=True) != root:
            raise RuntimeError("Use a canonical witness directory")
        directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstat(directory)
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise RuntimeError("Use a private witness directory")
            fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
            fd = os.open(f"{exercise}.handoff", flags, 0o600, dir_fd=directory)
            try:
                _record(fd, "claimed")
                os.fsync(directory)
                yield fd
            finally:
                os.close(fd)
        finally:
            os.close(directory)
    except OSError:
        raise RuntimeError("Witness unavailable or approval already used") from None


def run(
    root: Path,
    exercise: str,
    approved: str,
    *,
    prepare: Callable[[], object],
    fence: Callable[[], object],
    verify: Callable[[str], object],
    promote: Callable[[], object],
    reopen: Callable[[], object],
) -> dict[str, list[str]]:
    """Return completed action names, with checks named verify_<stage>.

    Use one persistent, canonical 0700 root with trusted, stable ancestors.
    The caller authenticates approval and supplies quiet, bounded callbacks.
    ValueError denotes invalid approval. RuntimeError denotes an unavailable
    witness, spent approval, or interrupted handoff. Never retry a claim.
    Even a missing completion record can mean a side effect took place.
    """
    if (
        type(exercise) is not str
        or type(approved) is not str
        or not re.fullmatch("[0-9a-f]{32}", exercise)
        or approved != exercise
    ):
        raise ValueError("Expected matching handoff approval")
    if os.name != "posix":
        raise RuntimeError("POSIX witness required")

    actions = (
        ("prepare", prepare),
        ("verify_before", lambda: verify("before")),
        ("fence", fence),
        ("verify_fenced", lambda: verify("fenced")),
        ("promote", promote),
        ("verify_promoted", lambda: verify("promoted")),
        ("reopen", reopen),
    )
    steps: list[str] = []
    with _claim(root, exercise) as fd:
        for name, action in actions:
            try:
                accepted = action() is True
            except (Exception, KeyboardInterrupt, SystemExit):
                # Callback errors may include credentials or site details.
                accepted = False
            if not accepted:
                _record(fd, f"failed {name}")
                raise RuntimeError(f"Handoff interrupted at {name}")
            _record(fd, name)
            steps.append(name)
    return {"steps": steps}
