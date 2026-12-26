# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# mapl/error/circuit_breaker.py
# Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

import logging
import threading
import time
from enum import Enum
from typing import Callable, Generic, Optional, TypeVar, cast

from ..core.result import Result

# NOTE: a LIBRARY must not configure the root logger (that hijacks the host's logging
# and emits INFO noise). Use a module logger; the host owns logging config.
logger = logging.getLogger(__name__)

T = TypeVar("T")
E = TypeVar("E")


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "CLOSED"  # Normal operation, requests allowed
    OPEN = "OPEN"  # Circuit is open, requests blocked
    HALF_OPEN = "HALF_OPEN"  # Testing if the circuit can be closed again


class CircuitBreaker(Generic[T, E]):
    """
    Thread-safe breaker. Callbacks run outside the state lock.

    Each execute call belongs to its admission generation. Failures (including
    raised exceptions) reopen a probing circuit. Recovery waits for concurrent
    probes. Manual record methods apply to the current state.

    The circuit breaker prevents cascading failures by stopping operations
    when a service is failing, and periodically testing if it has recovered.
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        reset_timeout: float = 30.0,
        half_open_max_calls: int = 1,
    ) -> None:
        """
        Initialize the circuit breaker.

        Args:
            failure_threshold: Number of failures before opening the circuit.
        reset_timeout: Time in seconds before testing if the circuit can be
            closed again.
            half_open_max_calls: Maximum number of calls allowed in half-open state.
        """
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.half_open_max_calls = half_open_max_calls

        self.state = CircuitState.CLOSED
        self.failure_count: int = 0
        #: Wall-clock instant of the last failure. Observable: exposed as a
        #: property by FailureDetector and fault_tolerance, and reported in
        #: get_statistics(), so an operator reading it expects an epoch.
        #: It is a record, never the input to a duration (ADR-163).
        self.last_failure_time: float = 0.0
        #: Monotonic companion, used for every "has the window elapsed"
        #: question. time.time() can step under NTP: measured, a +1h step
        #: skipped a 30s window entirely and a -1h step held the circuit open
        #: for 3599.8s against a 1s reset.
        #:
        #: perf_counter rather than monotonic: both are monotonic and
        #: unadjustable, but monotonic resolves to 15.6ms on Windows where
        #: perf_counter resolves to 100ns (ADR-163).
        self._last_failure_elapsed: Optional[float] = None
        self.half_open_calls: int = 0

        # The lock guards admission, completion, and manual state changes.
        self._lock = threading.RLock()
        self._generation = 0
        self._active_probes = 0
        self._stale_probes = 0

    def _transition(self, state: CircuitState) -> None:
        # Old callbacks still consume capacity until they actually return.
        self._generation += 1
        self._stale_probes += self._active_probes
        self._active_probes = 0
        self.half_open_calls = 0
        self.state = state

    def _since_last_failure(self) -> float:
        """Seconds elapsed since the last failure, on a clock that cannot step.

        Returns infinity when no failure has been recorded, so a window check
        reads as "long since elapsed" rather than measuring from epoch zero.
        """
        if self._last_failure_elapsed is None:
            return float("inf")
        return time.perf_counter() - self._last_failure_elapsed

    def execute(self, func: Callable[[], Result[T, E]]) -> Result[T, E]:
        """
        Execute a function with circuit breaker protection.

        Args:
            func: The function to execute.

        Returns:
            The result of the function, or an error if the circuit is open.
        """
        with self._lock:
            if not self.should_allow():
                if self.state == CircuitState.OPEN:
                    return Result.err(
                        cast(
                            E,
                            {
                                "errorType": "CIRCUIT_OPEN",
                                "message": "Circuit breaker is open",
                                "details": {
                                    "resetTimeout": self.reset_timeout,
                                    "timeRemaining": self.reset_timeout
                                    - self._since_last_failure(),
                                },
                            },
                        )
                    )

                logger.debug("Half-open call limit reached, blocking request")
                return Result.err(
                    cast(
                        E,
                        {
                            "errorType": "CIRCUIT_HALF_OPEN",
                            "message": (
                                "Circuit breaker is half-open and call limit reached"
                            ),
                            "details": {"maxCalls": self.half_open_max_calls},
                        },
                    )
                )

            generation = self._generation
            probe = self.state == CircuitState.HALF_OPEN
            if probe:
                self._active_probes += 1

        succeeded = False
        try:
            result = func()
            succeeded = result.is_ok()
            return result
        finally:
            self._complete(generation, probe, succeeded)

    def _complete(self, generation: int, probe: bool, succeeded: bool) -> None:
        with self._lock:
            if generation != self._generation:
                if probe:
                    self._stale_probes -= 1
                return
            if probe:
                self._active_probes -= 1
                self.half_open_calls -= 1
            if not succeeded:
                self.record_failure()
            elif not self.half_open_calls:
                self.record_success()

    def reset_window_elapsed(self) -> bool:
        """Whether the reset window has passed, measured monotonically.

        Exists so callers stop re-deriving the window from wall-clock fields.
        ``next_attempt_time`` (last_failure_time + reset_timeout) is a readable
        record, not a decision input: computed from the wall clock, it inherits
        exactly the NTP sensitivity this class no longer has (ADR-163).
        """
        with self._lock:
            return self._since_last_failure() >= self.reset_timeout

    def is_open(self) -> bool:
        """Check if the circuit is open."""
        with self._lock:
            return self.state == CircuitState.OPEN

    def is_closed(self) -> bool:
        """Check if the circuit is closed."""
        with self._lock:
            return self.state == CircuitState.CLOSED

    def is_half_open(self) -> bool:
        """Check if the circuit is half-open."""
        with self._lock:
            return self.state == CircuitState.HALF_OPEN

    def record_failure(self) -> None:
        """Record a failure without executing a function."""
        with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.time()
            self._last_failure_elapsed = time.perf_counter()
            if (
                self.state == CircuitState.CLOSED
                and self.failure_count >= self.failure_threshold
            ):
                logger.warning(
                    f"Failure threshold reached ({self.failure_count}), opening circuit"
                )
                self._transition(CircuitState.OPEN)
            elif self.state == CircuitState.HALF_OPEN:
                logger.info("Failure in half-open state, reopening circuit")
                self._transition(CircuitState.OPEN)

    def record_success(self) -> None:
        """Record a success without executing a function."""
        with self._lock:
            if self.state == CircuitState.HALF_OPEN:
                logger.info("Service recovered, closing circuit")
                self._transition(CircuitState.CLOSED)
                self.failure_count = 0
            elif self.state == CircuitState.CLOSED:
                self.failure_count = 0

    def should_allow(self) -> bool:
        """Check if a request should be allowed through the circuit breaker."""
        with self._lock:
            if self.state == CircuitState.CLOSED:
                return True
            if self.state == CircuitState.OPEN:
                if not self.reset_window_elapsed():
                    return False
                self._transition(CircuitState.HALF_OPEN)
                logger.info("Circuit half-open, testing service")
            if self.half_open_calls + self._stale_probes >= self.half_open_max_calls:
                return False
            self.half_open_calls += 1
            return True

    def reset(self) -> None:
        """Reset the circuit breaker to closed state."""
        with self._lock:
            logger.info("Circuit breaker manually reset to closed state")
            self._transition(CircuitState.CLOSED)
            self.failure_count = 0
            self.last_failure_time = 0
            self._last_failure_elapsed = None
