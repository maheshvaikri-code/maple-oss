"""Retry safety at configuration, failure and scheduling boundaries."""

import logging
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

import pytest

from maple.core.result import Result
from maple.error.recovery import RetryOptions, exponential_backoff, retry


@pytest.mark.parametrize("value", [False, True, -1, 0, 1.2, float("inf"), None])
def test_invalid_attempt_budget_rejected(value: Any) -> None:
    with pytest.raises(ValueError):
        RetryOptions(max_attempts=value)


@pytest.mark.parametrize(
    "options",
    [{"backoff": None}, {"retryable_errors": "AB"}, {"retryable_errors": [1]}],
)
def test_bad_options_rejected(options: Any) -> None:
    with pytest.raises(ValueError):
        RetryOptions(**options)


def test_mutated_options_checked_before_work() -> None:
    options = RetryOptions()
    options.max_attempts = 0
    operation = Mock()
    with pytest.raises(ValueError):
        retry(operation, options)
    operation.assert_not_called()


@pytest.mark.parametrize("value", [False, -1, "1", float("inf"), float("nan"), 10**400])
def test_invalid_delays_never_sleep(value: Any) -> None:
    for key in ("initial", "factor", "jitter", "max_delay"):
        with pytest.raises(ValueError):
            exponential_backoff(**{key: value})
    operation = Mock(return_value=Result.err("ordinary"))
    with patch("maple.error.recovery.time.sleep") as sleep:
        with pytest.raises(ValueError):
            retry(operation, RetryOptions(backoff=lambda _: value))
        operation.assert_called_once()
        sleep.assert_not_called()


def test_backoff_boundaries() -> None:
    with pytest.raises(ValueError):
        exponential_backoff(jitter=1.01)
    with pytest.raises(ValueError):
        exponential_backoff()(-1)
    with pytest.raises(ValueError):
        exponential_backoff()(10000)
    assert exponential_backoff(initial=0)(10000) == 0
    assert exponential_backoff(factor=2, max_delay=3)(10000) == 3
    assert exponential_backoff(initial=1e308, jitter=1, max_delay=4)(1) == 4
    assert exponential_backoff(initial=1, factor=0.5, jitter=0)(2) == 0.25
    assert exponential_backoff(initial=2.0**-1020, jitter=0, max_delay=100)(
        1024
    ) == pytest.approx(16)


@pytest.mark.parametrize(
    "error",
    [
        {"errorType": "TIMEOUT", "retryable": False},
        {"errorType": "COMMIT_UNCONFIRMED", "retryable": True},
        {"code": "outcome_unknown"},
        {"error": {"retryable": False}},
        {"outcome": "unknown"},
        SimpleNamespace(code="COMMIT_UNCONFIRMED"),
        SimpleNamespace(retryable=False),
        "UNKNOWN_OUTCOME",
    ],
)
def test_no_replay_even_if_allowed(error: Any) -> None:
    failure = Result[Any, Any].err(error)
    for allowed in (
        None,
        ["TIMEOUT", "UNKNOWN_ERROR", "COMMIT_UNCONFIRMED", str(type(error))],
    ):
        operation = Mock(return_value=failure)
        backoff = Mock(return_value=0)
        assert (
            retry(operation, RetryOptions(backoff=backoff, retryable_errors=allowed))
            is failure
        )
        operation.assert_called_once()
        backoff.assert_not_called()


def test_ordinary_failures_preserve_budget_and_redact_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    failure = Result[Any, Any].err({"errorType": "sensitive"})
    caplog.set_level(logging.DEBUG, logger="maple.error.recovery")
    with patch("maple.error.recovery.time.sleep") as sleep:
        operation = Mock(side_effect=[failure, Result.ok(5)])
        assert retry(operation, RetryOptions()).unwrap() == 5
        sleep.assert_called_once_with(0.2)
        assert retry(lambda: failure, RetryOptions(retryable_errors=[])) is failure
    assert "sensitive" not in caplog.text


def test_unrepresentable_sleep_does_not_replay() -> None:
    operation = Mock(return_value=Result.err("ordinary"))
    with patch("maple.error.recovery.time.sleep") as sleep:
        with pytest.raises(ValueError, match="platform"):
            retry(operation, RetryOptions(backoff=lambda _: 1e100))
        operation.assert_called_once()
        sleep.assert_not_called()


def test_extreme_attempts_respect_cap_and_factor() -> None:
    for factor, expected in ((0.5, 0.0), (1, 1.0), (2, 3.0)):
        backoff = exponential_backoff(initial=1, factor=factor, jitter=0, max_delay=3)
        assert backoff(10**400) == expected
