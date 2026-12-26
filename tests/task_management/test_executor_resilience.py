"""Failure injection for the executor's delayed retries."""

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Iterator
from unittest.mock import MagicMock

import pytest

from maple.core.result import Result
from maple.task_management import fault_tolerance as ft
from maple.task_management.task_queue import Task, TaskQueue


@pytest.fixture
def executor() -> Iterator[ft.FaultTolerantExecutor]:
    queue = MagicMock(spec=TaskQueue)
    queue.get_task.side_effect = lambda key: Result.ok(Task(key, "job", {}))
    policy = ft.FaultTolerancePolicy(
        base_delay=300, jitter=False, circuit_breaker_enabled=False
    )
    worker = ft.FaultTolerantExecutor(queue, MagicMock(), policy)
    try:
        yield worker
    finally:
        worker.stop_executor()


def fail(worker: ft.FaultTolerantExecutor, key: str) -> Result[str, str]:
    return worker.handle_task_failure(key, "a", ft.FailureType.UNKNOWN_ERROR, "failed")


def test_bounded_lazy_worker_and_concurrent_duplicates(
    executor: ft.FaultTolerantExecutor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ft, "_MAX_PENDING_RETRIES", 2)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: fail(executor, "first"), range(16)))
    assert sum(r.is_ok() for r in results) == 1
    assert executor.task_retry_counts == {"first": 1}
    thread = executor._executor_thread
    assert thread and thread.is_alive()
    assert fail(executor, "second").unwrap() == "retry"
    assert executor._executor_thread is thread
    assert "full" in fail(executor, "third").unwrap_err()
    executor.stop_executor()
    assert not thread.is_alive()
    assert fail(executor, "stopped").is_err()
    executor.start_executor()
    executor.policy.base_delay = 0
    delivered = threading.Event()

    def requeue(key: str) -> Result[None, str]:
        delivered.set()
        return Result.ok(None)

    queue = executor.task_queue
    assert isinstance(queue, MagicMock)
    queue.requeue_task.side_effect = requeue
    assert fail(executor, "fresh").unwrap() == "retry"
    assert delivered.wait(2)
    executor.stop_executor()
    queue.requeue_task.assert_called_once_with("fresh")


def test_earlier_deadline_wakes_worker_and_exceptions_are_isolated(
    executor: ft.FaultTolerantExecutor, caplog: pytest.LogCaptureFixture
) -> None:
    calls = []
    delivered = threading.Event()

    def requeue(key: str) -> Result[None, str]:
        calls.append(key)
        if key == "broken":
            raise RuntimeError("secret")
        delivered.set()
        return Result.ok(None)

    queue = executor.task_queue
    assert isinstance(queue, MagicMock)
    queue.requeue_task.side_effect = requeue

    def broken_callback(record: ft.FailureRecord) -> None:
        raise ValueError("secret")

    seen = []
    executor.add_failure_callback(broken_callback)
    executor.add_failure_callback(lambda record: seen.append(record.task_id))
    assert fail(executor, "later").is_ok()
    executor.policy.base_delay = 0
    assert fail(executor, "broken").is_ok()
    assert fail(executor, "ok").is_ok()
    assert delivered.wait(2)
    executor.stop_executor()
    assert calls == ["broken", "ok"]
    assert seen == ["later", "broken", "ok"]
    assert "secret" not in caplog.text
    assert executor.get_fault_tolerance_stats()["failed_recoveries"] == 1
    assert executor.get_fault_tolerance_stats()["successful_recoveries"] == 1


def test_callback_restart_cannot_schedule_old_failure(
    executor: ft.FaultTolerantExecutor,
) -> None:
    def restart(record: ft.FailureRecord) -> None:
        executor.stop_executor()
        executor.start_executor()

    executor.add_failure_callback(restart)
    assert fail(executor, "old").is_err()
    queue = executor.task_queue
    assert isinstance(queue, MagicMock)
    queue.update_task_status.assert_not_called()
    queue.requeue_task.assert_not_called()


def test_stop_interrupts_default_dependency_wait(
    executor: ft.FaultTolerantExecutor, monkeypatch: pytest.MonkeyPatch
) -> None:
    waiting = threading.Event()
    wait = executor._stopped.wait

    def observe_wait(timeout: float) -> bool:
        waiting.set()
        return wait(timeout)

    monkeypatch.setattr(executor._stopped, "wait", observe_wait)
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(
            executor.handle_task_failure,
            "waiting",
            "a",
            ft.FailureType.DEPENDENCY_FAILURE,
            "failed",
        )
        assert waiting.wait(2)
        executor.stop_executor()
        executor.start_executor()
        assert result.result(timeout=2).is_err()
    assert executor.get_fault_tolerance_stats()["successful_recoveries"] == 0


def test_retry_limit_still_applies_after_cancelled_timer(
    executor: ft.FaultTolerantExecutor,
) -> None:
    executor.policy.max_retries = 2
    assert fail(executor, "job").unwrap() == "retry"
    executor.stop_executor()
    executor.start_executor()
    assert fail(executor, "job").unwrap() == "abandoned"
    queue = executor.task_queue
    assert isinstance(queue, MagicMock)
    queue.requeue_task.assert_not_called()
    queue.update_task_status.assert_called_once_with(
        "job", ft.TaskStatus.FAILED, error="failed"
    )


def test_active_requeue_reserves_slot_until_return(
    executor: ft.FaultTolerantExecutor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ft, "_MAX_PENDING_RETRIES", 1)
    executor.policy.base_delay = 0
    active = threading.Event()
    release = threading.Event()

    def requeue(key: str) -> Result[None, str]:
        active.set()
        if not release.wait(2):
            return Result.err("timeout")
        return Result.ok(None)

    queue = executor.task_queue
    assert isinstance(queue, MagicMock)
    queue.requeue_task.side_effect = requeue
    try:
        assert fail(executor, "job").is_ok()
        assert active.wait(2)
        assert "pending" in fail(executor, "job").unwrap_err()
        assert "full" in fail(executor, "other").unwrap_err()
    finally:
        release.set()
    executor.stop_executor()
    assert executor.get_fault_tolerance_stats()["successful_recoveries"] == 1


def test_restart_during_discovery_does_not_reassign_old_task(
    executor: ft.FaultTolerantExecutor,
) -> None:
    scheduler = executor.scheduler
    assert isinstance(scheduler, MagicMock)

    def discover(status: str) -> list:
        executor.stop_executor()
        executor.start_executor()
        return [MagicMock(agent_id="other")]

    scheduler.agent_registry.list_agents.side_effect = discover
    result = executor.handle_task_failure(
        "job", "a", ft.FailureType.AGENT_FAILURE, "failed"
    )
    assert result.is_err()
    scheduler._assign_task_to_agent.assert_not_called()


def test_delay_cap_after_scaling_and_jitter(
    executor: ft.FaultTolerantExecutor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ft.random, "uniform", lambda low, high: high)
    executor.policy.jitter = True
    executor.policy.base_delay = 1.0
    for strategy in (ft.RetryStrategy.EXPONENTIAL_BACKOFF, ft.RetryStrategy.ADAPTIVE):
        executor.policy.retry_strategy = strategy
        assert executor._calculate_retry_delay(10**12) == 300
    executor.policy.retry_strategy = ft.RetryStrategy.FIXED_INTERVAL
    executor.policy.base_delay = 300
    assert executor._calculate_retry_delay(0) == 300
    with executor._lock:
        assert executor.handle_task_failure(
            "busy", "a", ft.FailureType.RESOURCE_EXHAUSTION, "busy"
        ).is_ok()
        assert executor._delays[0][0] <= ft.time.perf_counter() + 300


def test_bad_policy_rejected_before_failure_accounting(
    executor: ft.FaultTolerantExecutor,
) -> None:
    for invalid in (float("nan"), -1, float("inf"), True):
        executor.policy.max_delay = invalid
        assert fail(executor, "invalid").is_err()
    assert not executor.task_retry_counts
