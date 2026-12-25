# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Local, nonblocking admission control for a single managed binding."""

import sys
import time
from collections import deque
from dataclasses import dataclass
from threading import Lock
from typing import Callable, Deque, Dict, Optional

from .contract import ConnectError

__all__ = ["Guard", "Limits"]


@dataclass(frozen=True)
class Limits:
    """Immutable per-binding limits. Window and cooldown are in seconds."""

    calls: int = 60
    window: float = 60
    concurrency: int = 8
    failures: int = 3
    cooldown: float = 30

    def __post_init__(self) -> None:
        for count in (self.calls, self.concurrency, self.failures):
            if type(count) is not int or count <= 0:
                raise ConnectError("invalid")
        for seconds in (self.window, self.cooldown):
            if type(seconds) not in (int, float):
                raise ConnectError("invalid")
            if not 0 < seconds <= sys.float_info.max:
                raise ConnectError("invalid")


class Guard:
    """Thread-safe guard requiring a nonblocking monotonic clock."""

    def __init__(
        self, limits: Limits, clock: Callable[[], float] = time.monotonic
    ) -> None:
        if type(limits) is not Limits or not callable(clock):
            raise ConnectError("invalid")
        self._limits = limits
        self._clock = clock
        self._last: Optional[float] = None
        self._lock = Lock()
        self._starts: Deque[float] = deque()
        self._generation = object()
        self._active: Dict[object, object] = {}
        self._opened: Optional[float] = None
        self._probe: Optional[object] = None
        self._streak = 0
        self._successes = 0
        self._failures = 0
        self._rejections = dict(rate_limited=0, busy=0, circuit_open=0)

    def _now(self) -> float:
        try:
            value = self._clock()
            if (
                type(value) in (int, float)
                and -sys.float_info.max <= value <= sys.float_info.max
                and (self._last is None or value >= self._last)
            ):
                self._last = float(value)
                return self._last
        except Exception:
            pass
        raise ConnectError("failed")

    def _cooldown(self, now: float) -> float:
        if self._opened is None:
            if self._streak < self._limits.failures:
                return 0
            # A clock fault during trip defers the whole cooldown until recovery.
            self._opened = now
        return max(0.0, self._limits.cooldown - (now - self._opened))

    def _rate_wait(self, now: float) -> float:
        while self._starts and now - self._starts[0] >= self._limits.window:
            self._starts.popleft()
        if len(self._starts) < self._limits.calls:
            return 0
        return self._limits.window - (now - self._starts[0])

    def acquire(self) -> object:
        """Reserve one call. Always finish an admitted ticket exactly once."""
        with self._lock:
            now = self._now()
            if self._probe is not None or self._cooldown(now):
                code = "circuit_open"
            elif len(self._active) >= self._limits.concurrency:
                code = "busy"
            elif self._rate_wait(now):
                code = "rate_limited"
            else:
                ticket = object()
                self._starts.append(now)
                self._active[ticket] = self._generation
                if self._opened is not None:
                    self._probe = ticket
                return ticket
            self._rejections[code] += 1
            raise ConnectError(code)

    def finish(self, ticket: object, outcome: str) -> None:
        """Settle a ticket. Cancelled calls keep their rate charge."""
        if type(outcome) is not str or outcome not in (
            "success",
            "failed",
            "cancelled",
        ):
            raise ConnectError("invalid")
        with self._lock:
            if type(ticket) is not object or ticket not in self._active:
                raise ConnectError("invalid")
            generation = self._active.pop(ticket)
            if ticket is self._probe:
                self._probe = None
            if outcome == "cancelled":
                return
            self._successes += outcome == "success"
            self._failures += outcome == "failed"
            # Pre-trip calls contribute only to lifetime totals.
            if generation is not self._generation:
                return
            if outcome == "success":
                self._streak = 0
                self._opened = None
                return
            self._streak += 1
            if self._streak >= self._limits.failures:
                self._generation = object()
                self._opened = None
                self._opened = self._now()

    def snapshot(self) -> Dict[str, object]:
        """Report passive health. Retry delay covers timed limits only."""
        with self._lock:
            now = self._now()
            cooldown = self._cooldown(now)
            state = "closed"
            if self._opened is not None:
                state = "open" if cooldown else "half_open"
            condition = "healthy" if self._successes else "unknown"
            if self._streak:
                condition = "degraded"
            if state != "closed":
                condition = "unavailable" if state == "open" else "recovering"
            return {
                "condition": condition,
                "consecutive_failures": self._streak,
                "state": state,
                "successes": self._successes,
                "failures": self._failures,
                "in_flight": len(self._active),
                "retry_after": max(cooldown, self._rate_wait(now)),
                **self._rejections,
            }
