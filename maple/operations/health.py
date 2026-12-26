# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Process-local readiness and graceful shutdown."""

from __future__ import annotations

import re
import threading

_NAME = re.compile(r"[a-zA-Z0-9_.-]{1,64}")


class Health:
    """Admit work while dependencies are healthy and capacity remains."""

    def __init__(self, max_active: int = 32) -> None:
        if type(max_active) is not int or max_active < 1:
            raise ValueError("max_active must be a positive integer")
        self._limit = max_active
        self._active = 0
        self._draining = False
        self._dependencies: dict[str, bool] = {}
        self._condition = threading.Condition()

    def _ready(self) -> bool:
        return (
            not self._draining
            and self._active < self._limit
            and all(self._dependencies.values())
        )

    def enter(self) -> bool:
        """Reserve one slot if ready. Pair each True with leave in finally."""
        with self._condition:
            if not self._ready():
                return False
            self._active += 1
            return True

    def leave(self) -> None:
        """Release one slot and wake waiting shutdown callers when idle."""
        with self._condition:
            if not self._active:
                raise RuntimeError("leave without active work")
            self._active -= 1
            if not self._active:
                self._condition.notify_all()

    def drain(self, timeout: float) -> bool:
        """Close permanently and wait up to timeout seconds for idle."""
        if (
            type(timeout) not in (int, float)
            or not 0 <= timeout <= threading.TIMEOUT_MAX
        ):
            raise ValueError("timeout out of range")
        with self._condition:
            self._draining = True
            return self._condition.wait_for(lambda: self._active == 0, timeout)

    def dependency(self, name: str, healthy: bool) -> None:
        """Update one of up to 64 host-defined dependency checks."""
        if type(name) is not str or not _NAME.fullmatch(name):
            raise ValueError("invalid dependency name")
        if type(healthy) is not bool:
            raise ValueError("healthy must be boolean")
        with self._condition:
            checks = self._dependencies
            if name not in checks and len(checks) >= 64:
                raise ValueError("dependency limit reached")
            checks[name] = healthy

    def snapshot(self) -> dict:
        """Return a consistent detached view of admission state."""
        with self._condition:
            return dict(
                ready=self._ready(),
                active=self._active,
                max_active=self._limit,
                draining=self._draining,
                dependencies=self._dependencies.copy(),
            )
