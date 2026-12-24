# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# mapl/error/recovery.py
# Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

import logging
import random
import time
from dataclasses import dataclass
from typing import Callable, Optional, TypeVar, cast

from ..core.result import Result

# NOTE: a LIBRARY must not configure the root logger (that hijacks the host's logging
# and emits INFO noise). Use a module logger; the host owns logging config.
logger = logging.getLogger(__name__)

T = TypeVar("T")
E = TypeVar("E")


@dataclass
class RetryOptions:
    """Options for retry operations."""

    max_attempts: int = 3
    backoff: Callable[[int], float] = lambda attempt: 0.1 * (
        2**attempt
    )  # Exponential backoff
    retryable_errors: Optional[list] = None  # None means retry all errors


def retry(func: Callable[[], Result[T, E]], options: RetryOptions) -> Result[T, E]:
    """
    Retry a function with the specified options.

    Args:
        func: The function to retry.
        options: Options for retrying.

    Returns:
        The result of the function, or the last error if all attempts fail.
    """
    attempt = 0
    last_error = None

    while attempt < options.max_attempts:
        # Execute the function
        result = func()

        # If successful, return the result
        if result.is_ok():
            return result

        # If not successful, check if we should retry
        error = result.unwrap_err()
        last_error = error

        # Check if this error is retryable
        if options.retryable_errors is not None:
            error_type = (
                error.get("errorType", "UNKNOWN_ERROR")
                if isinstance(error, dict)
                else str(type(error))
            )
            if error_type not in options.retryable_errors:
                logger.debug(f"Error {error_type} is not retryable, giving up")
                return result

        # If we've reached the maximum attempts, give up
        attempt += 1
        if attempt >= options.max_attempts:
            logger.debug(
                f"Maximum retry attempts ({options.max_attempts}) reached, giving up"
            )
            return result

        # Calculate backoff time
        delay = options.backoff(attempt)

        logger.debug(
            f"Retrying after {delay}s (attempt {attempt}/{options.max_attempts})"
        )
        time.sleep(delay)

    # This should never be reached, but just in case
    return Result.err(cast(E, last_error))


def exponential_backoff(
    initial: float = 0.1,
    factor: float = 2.0,
    jitter: float = 0.1,
    max_delay: Optional[float] = None,
) -> Callable[[int], float]:
    """
    Create an exponential backoff function.

    Args:
        initial: Initial delay in seconds.
        factor: Multiplication factor for each attempt.
        jitter: Random jitter factor (0-1) to add to the delay.
        max_delay: Optional ceiling (seconds) on the per-attempt delay. Without it the
            delay grows unbounded (``initial * factor ** attempt``), so a large
    ``RetryOptions.max_attempts`` can stall a caller that holds a resource
    across
            the backoff (e.g. a reserved worker slot). When set, the returned delay --
            INCLUDING jitter -- never exceeds ``max_delay``.

    Returns:
        A function that calculates the delay for each attempt.
    """

    def backoff(attempt: int) -> float:
        delay = initial * (factor**attempt)
        if jitter > 0:
            delay += delay * random.uniform(0, jitter)
        if max_delay is not None:
            delay = min(delay, max_delay)
        return delay

    return backoff
