# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Operator-side verification of complete, independently pinned audit windows."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import archive, audit
from .db import DurableError


@dataclass(frozen=True)
class Retention:
    """Trusted clock and strictest applicable policy across the whole window."""

    now: int
    retention_seconds: int
    held: bool


def _current(policy: Callable[[], Retention | None]) -> Retention:
    value = policy()
    if type(value) is not Retention:
        raise DurableError("INVALID_AUDIT_POLICY")
    return value


@dataclass(frozen=True)
class CustodyWindow:
    """Provision from the custodian's independent register, never from the sender."""

    root: Path
    source: str
    workspace: str
    cutover: str
    first: int
    last: int
    pins: tuple[audit.Anchor, ...]

    @property
    def directory(self) -> Path:
        """Pre-provision one private directory per case-sensitive source."""
        if not audit._identifier(self.source):
            raise DurableError("CUSTODY_SOURCE")
        return self.root / self.source.encode("ascii").hex()

    def _validate(self) -> None:
        audit._header(self.workspace, self.cutover)
        if (
            type(self.pins) is not tuple
            or not 1 <= len(self.pins) <= audit._MAX_BATCHES
            or not audit._number(self.first)
            or not audit._number(self.last)
        ):
            raise DurableError("INVALID_AUDIT")
        # Reject out-of-scope lookups before touching any archive file.
        expected = self.first
        for pin in self.pins:
            archive._name(pin)
            if pin.workspace != self.workspace or pin.cutover != self.cutover:
                raise DurableError("AUDIT_ALTERED")
            if pin.first != expected:
                raise DurableError("AUDIT_GAP")
            expected = pin.last + 1
        if expected != self.last + 1:
            raise DurableError("AUDIT_GAP")

    def _verify(self, data: tuple[bytes, ...], policy: Retention) -> None:
        if type(data) is not tuple or len(data) != len(self.pins):
            raise DurableError("AUDIT_GAP")
        for batch, pin in zip(data, self.pins):
            if not audit.archive_eligible(
                batch,
                pin,
                now=policy.now,
                retention_seconds=policy.retention_seconds,
                held=policy.held,
            ):
                raise DurableError("ARCHIVE_INELIGIBLE")

    def check(self, *, policy: Callable[[], Retention | None]) -> None:
        """Re-read the full window and apply current policy without modifying it."""
        self._validate()
        directory = self.directory
        data = tuple(archive.read_batch(directory, pin) for pin in self.pins)
        self._verify(data, _current(policy))

    def ingest(
        self,
        data: tuple[bytes, ...],
        *,
        source: str,
        policy: Callable[[], Retention | None],
    ) -> None:
        """Require authenticated source identity and verify every batch before copy."""
        if not audit._identifier(source) or source != self.source:
            raise DurableError("CUSTODY_SOURCE")
        self._validate()
        directory = self.directory
        self._verify(data, _current(policy))
        for batch, pin in zip(data, self.pins):
            live = _current(policy)
            archive.publish(
                directory,
                batch,
                pin,
                now=live.now,
                retention_seconds=live.retention_seconds,
                held=live.held,
            )
        self.check(policy=policy)
