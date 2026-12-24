# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Single-use promotion for a trusted, quiesced pair under external control."""

from __future__ import annotations

import os
import re
import secrets
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .db import Database, DurableError
from .readiness import _validate_ledger, promotion_report

_POSIX = os.name == "posix"


@dataclass(frozen=True)
class Position:
    cluster: int
    timeline: int
    position: int

    def __post_init__(self) -> None:
        if any(
            type(v) is not int or v <= 0 or v >= 2**64
            for v in (self.cluster, self.timeline, self.position)
        ):
            raise DurableError("INVALID_WATERMARK")


class Pair(Protocol):
    """Trusted controller adapter. Never accept these operations from a worker."""

    @property
    def candidate(self) -> Database: ...

    def current(self) -> Position:
        """Check the live synchronous pair and return final primary WAL."""
        ...

    def fence(self) -> None:
        """Stop the writer and prevent restart even on controller failure."""
        ...

    def held(self) -> bool:
        """Confirm continuous writer exclusion and dispatch quiescence."""
        ...

    def replay(self) -> Position:
        """Read candidate identity and replay point."""
        ...

    def promote(self) -> None:
        """Promote this candidate exactly once while exclusion is held."""
        ...

    def verify(self) -> bool:
        """Confirm the resulting primary, ancestry and receipts."""
        ...


def sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@dataclass(frozen=True)
class Controller:
    """Pin one authorization in a trusted controller, outside both servers.

    All invocations for the pair must share the same private local directory.
    Never remove the attempt marker or retry on an uncertain outcome.
    """

    authority: Path
    token: str = field(repr=False)
    target: Position
    receipt_ids: tuple[str, ...]

    def run(self, request: str, pair: Pair) -> None:
        if not _POSIX:
            raise DurableError("UNSAFE_AUTHORITY")
        directory = self.authority.lstat()
        if (
            not stat.S_ISDIR(directory.st_mode)
            or directory.st_mode & 0o077
            or directory.st_uid != os.geteuid()
        ):
            raise DurableError("UNSAFE_AUTHORITY")
        if (
            type(request) is not str
            or not re.fullmatch("[0-9a-f]{32}", request)
            or not secrets.compare_digest(request, self.token)
        ):
            raise DurableError("STALE_REQUEST")
        if not self.receipt_ids:
            raise DurableError("INVALID_LEDGER")
        _validate_ledger(self.receipt_ids)
        # One atomic, permanent claim per pair, independent of request ID.
        # Persist before issuing even the first command with side effects.
        try:
            (self.authority / "attempted").mkdir(mode=0o700)
        except FileExistsError:
            raise DurableError("AUTHORIZATION_CONSUMED") from None
        sync_directory(self.authority)
        if pair.current() != self.target:
            raise DurableError("STALE_WATERMARK")
        pair.fence()
        if pair.held() is not True:
            raise DurableError("FENCE_UNCONFIRMED")
        seen = pair.replay()
        if (
            seen.cluster != self.target.cluster
            or seen.timeline != self.target.timeline
            or seen.position < self.target.position
        ):
            raise DurableError("REPLAY_UNCONFIRMED")
        high, low = divmod(self.target.position, 1 << 32)
        report = promotion_report(
            pair.candidate,
            writer_fenced=True,
            dispatch_stopped=True,
            receipt_ids=self.receipt_ids,
            required_lsn=f"{high:X}/{low:X}",
        )
        if report.blockers or report.receipts != len(self.receipt_ids):
            raise DurableError("PROMOTION_BLOCKED")
        if pair.held() is not True:
            raise DurableError("FENCE_UNCONFIRMED")
        pair.promote()
        if pair.verify() is not True or pair.held() is not True:
            raise DurableError("PROMOTION_UNCONFIRMED")
