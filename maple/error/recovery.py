# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# mapl/error/recovery.py
# Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

import logging
import math
import random
import time
from dataclasses import dataclass
from threading import TIMEOUT_MAX
from typing import Callable, Mapping, Optional, TypeVar

from ..core.result import Result

# NOTE: a LIBRARY must not configure the root logger (that hijacks the host's logging
# and emits INFO noise). Use a module logger; the host owns logging config.
logger = logging.getLogger(__name__)

T = TypeVar("T")
E = TypeVar("E")


def _number(name: str, value: float) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            number = float(value)
        except OverflowError as exc:
            raise ValueError(f"{name} is too large") from exc
        if math.isfinite(number) and number >= 0:
            return number
    raise ValueError(f"{name} must be a finite nonnegative number")


def exponential_backoff(
    initial: float = 0.1,
    factor: float = 2.0,
    jitter: float = 0.1,
    max_delay: Optional[float] = None,
) -> Callable[[int], float]:
    """Return initial * factor ** attempt with additive jitter in [0, 1].

    The optional ceiling includes jitter. Without a ceiling, unrepresentable
    delays raise ValueError. Attempt numbering starts at zero.
    """
    initial = _number("initial", initial)
    factor = _number("factor", factor)
    jitter = _number("jitter", jitter)
    if jitter > 1:
        raise ValueError("jitter must be at most 1")
    if max_delay is not None:
        max_delay = _number("max_delay", max_delay)

    def backoff(attempt: int) -> float:
        if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 0:
            raise ValueError("attempt must be a nonnegative integer")
        if initial == 0 or max_delay == 0:
            return 0.0
        try:
            delay = initial * factor**attempt
        except OverflowError:
            # The power alone can overflow even when a tiny initial keeps
            # the product representable. Recover that product in log space.
            if factor == 1:
                delay = initial
            elif factor < 1:
                delay = 0.0
            else:
                try:
                    delay = 2.0 ** (math.log2(initial) + attempt * math.log2(factor))
                except OverflowError:
                    delay = math.inf
        if max_delay is not None and delay >= max_delay:
            return max_delay
        if jitter:
            delay += delay * random.uniform(0, jitter)
        if max_delay is not None:
            delay = min(delay, max_delay)
        return _number("delay", delay)

    return backoff


@dataclass
class RetryOptions:
    """Attempt budget, delay function and optional list of allowed error types."""

    max_attempts: int = 3
    backoff: Callable[[int], float] = exponential_backoff(jitter=0)
    retryable_errors: Optional[list] = None

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        if (
            isinstance(self.max_attempts, bool)
            or not isinstance(self.max_attempts, int)
            or self.max_attempts < 1
        ):
            raise ValueError("max_attempts must be a positive integer")
        if not callable(self.backoff):
            raise ValueError("backoff must be callable")
        if self.retryable_errors is not None and (
            not isinstance(self.retryable_errors, list)
            or not all(isinstance(code, str) and code for code in self.retryable_errors)
        ):
            raise ValueError("retryable_errors must be a list of nonempty strings")


def _field(error: object, name: str) -> object:
    if isinstance(error, Mapping):
        return error.get(name)
    return getattr(error, name, None)


def _unsafe_to_retry(error: object) -> bool:
    # Operations failures can wrap a public error mapping under 'error'.
    for item in (error, _field(error, "error")):
        if _field(item, "retryable") is False:
            return True
        outcome = _field(item, "outcome")
        if isinstance(outcome, str) and outcome.lower() == "unknown":
            return True
        for code in (item, _field(item, "errorType"), _field(item, "code")):
            if isinstance(code, str) and code.upper() in (
                "COMMIT_UNCONFIRMED",
                "OUTCOME_UNKNOWN",
                "UNKNOWN_OUTCOME",
            ):
                return True
    return False


def retry(func: Callable[[], Result[T, E]], options: RetryOptions) -> Result[T, E]:
    """Retry an idempotent operation within the configured attempt budget.

    None authorizes ordinary errors. Explicit retry prohibitions and unknown
    outcomes override the allowlist. Invalid delays raise ValueError before sleep.
    """
    options._validate()
    attempts = options.max_attempts
    result = func()
    for attempt in range(1, attempts):
        if result.is_ok():
            return result
        error = result.unwrap_err()
        if _unsafe_to_retry(error):
            return result
        if options.retryable_errors is not None:
            error_type = (
                error.get("errorType", "UNKNOWN_ERROR")
                if isinstance(error, dict)
                else str(type(error))
            )
            if error_type not in options.retryable_errors:
                return result

        delay = _number("delay", options.backoff(attempt))
        if delay > TIMEOUT_MAX:
            raise ValueError("delay exceeds platform timeout limit")
        logger.debug("Retrying after %ss (attempt %s/%s)", delay, attempt, attempts)
        time.sleep(delay)
        result = func()
    return result
