"""Capacity, selective polling and ordering under contention."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event, current_thread
from typing import Iterator, Optional
from unittest.mock import patch

import pytest

from maple.task_management.task_queue import Task, TaskPriority, TaskQueue, TaskStatus


@pytest.fixture
def queue() -> Iterator[TaskQueue]:
    queue = TaskQueue(max_queue_size=8)
    queue.start()
    try:
        yield queue
    finally:
        queue.stop()


def test_cancellation_and_direct_assignment_release_exactly_one_slot() -> None:
    queue = TaskQueue(max_queue_size=1)
    for _ in range(10):
        task_id = queue.submit_task("work", {}).unwrap()
        assert queue.submit_task("overflow", {}, TaskPriority.HIGH).is_err()
        queue.cancel_task(task_id).unwrap()
        queue.cancel_task(task_id).unwrap()
    first = queue.submit_task("work", {}).unwrap()
    queue.assign_task(first, "worker").unwrap()
    queue.submit_task("replacement", {}).unwrap()
    assert queue.submit_task("overflow", {}).is_err()


def test_warm_miss_avoids_heap_scan_and_new_work_rechecks_capabilities(
    queue: TaskQueue,
) -> None:
    queue.submit_task("bulk", {}).unwrap()
    heap = queue.priority_queues[TaskPriority.NORMAL]
    with patch.object(heap, "get_nowait", wraps=heap.get_nowait) as pop:
        assert queue.get_next_task([], 0, ["mail", "fax"]).unwrap() is None
        pop.reset_mock()
        assert queue.get_next_task(["send"], 0, ["fax", "mail"]).unwrap() is None
        pop.assert_not_called()
    task_id = queue.submit_task("mail", {}, requirements=["send"]).unwrap()
    assert queue.get_next_task([], 0, ["mail"]).unwrap() is None
    assert (
        queue.get_next_task(["send"], 0, ["mail"]).unwrap()
        is queue.get_task(task_id).unwrap()
    )


def test_retry_keeps_fifo_position_across_deferral_and_priority(
    queue: TaskQueue,
) -> None:
    retry = queue.submit_task("mail", {}).unwrap()
    queue.assign_task(retry, "worker").unwrap()
    queue.fail_task(retry, "worker", "offline").unwrap()
    first = queue.submit_task("mail", {}).unwrap()
    queue.requeue_task(retry, "worker").unwrap()
    queue.submit_task("mail", {}, TaskPriority.CRITICAL, requirements=["gpu"])
    urgent = queue.submit_task("mail", {}, TaskPriority.HIGH).unwrap()
    assert queue.get_next_task([], 0, ["other"]).unwrap() is None
    for expected in (urgent, first, retry):
        task = queue.get_next_task([], 0, ["mail"]).unwrap()
        assert task is not None and task.task_id == expected
    assert queue.get_next_task([], 0).unwrap() is None


def test_retry_full_is_atomic_and_cancellation_permits_retry(queue: TaskQueue) -> None:
    retry = queue.submit_task("retry", {}).unwrap()
    queue.assign_task(retry, "worker").unwrap()
    before = replace(queue.fail_task(retry, "worker", "offline").unwrap())
    ids = [queue.submit_task("bulk", {}).unwrap() for _ in range(queue.max_queue_size)]
    assert queue.requeue_task(retry, "worker").is_err()
    assert queue.get_task(retry).unwrap() == before
    assert queue.get_next_task([], 0, ["retry"]).unwrap() is None
    queue.cancel_task(ids[-1]).unwrap()
    queue.requeue_task(retry, "worker").unwrap()
    task = queue.get_next_task([], 0, ["retry"]).unwrap()
    assert task is not None and task.task_id == retry and task.retry_count == 1


@pytest.mark.parametrize("retry", [True, False])
def test_only_eligible_waiter_claims_work(queue: TaskQueue, retry: bool) -> None:
    if retry:
        task_id = queue.submit_task("mail", {}).unwrap()
        queue.assign_task(task_id, "worker").unwrap()
        queue.fail_task(task_id, "worker", "offline").unwrap()

    waiting = {"bulk": Event(), "mail": Event()}
    wait = queue._condition.wait

    def observe_wait(timeout: Optional[float] = None) -> bool:
        waiting[current_thread().name].set()
        return wait(timeout)

    def consume(name: str) -> Optional[Task]:
        current_thread().name = name
        return queue.get_next_task([], 5, [name]).unwrap()

    with patch.object(queue._condition, "wait", observe_wait), ThreadPoolExecutor(
        max_workers=2
    ) as pool:
        try:
            bulk = pool.submit(consume, "bulk")
            assert waiting["bulk"].wait(2)
            mail = pool.submit(consume, "mail")
            assert waiting["mail"].wait(2)
            if retry:
                queue.requeue_task(task_id, "worker").unwrap()
            else:
                task_id = queue.submit_task("mail", {}).unwrap()
            task = mail.result(timeout=2)
            assert task is not None and task.task_id == task_id
            assert task.status == TaskStatus.ASSIGNED
        finally:
            queue.stop()
        assert bulk.result(timeout=2) is None


def test_cancel_reclaims_original_slot_after_priority_promotion() -> None:
    queue = TaskQueue(max_queue_size=1)
    task_id = queue.submit_task("bulk", {}).unwrap()
    queue.get_task(task_id).unwrap().priority = TaskPriority.CRITICAL
    queue.cancel_task(task_id).unwrap()
    queue.submit_task("replacement", {}).unwrap()


def test_type_cache_is_bounded_and_status_restoration_invalidates_it(
    queue: TaskQueue,
) -> None:
    task_id = queue.submit_task("mail", {}).unwrap()
    queue.update_task_status(task_id, TaskStatus.FAILED).unwrap()
    for index in range(300):
        assert queue.get_next_task([], 0, [str(index)]).unwrap() is None
    assert queue.get_next_task([], 0, ["mail"]).unwrap() is None
    for heap in queue.priority_queues.values():
        assert len(getattr(heap, "absent_types")) <= 256
    queue.update_task_status(task_id, TaskStatus.QUEUED).unwrap()
    task = queue.get_next_task([], 0, ["mail"]).unwrap()
    assert task is not None and task.task_id == task_id


def test_concurrent_consumers_claim_each_task_once(queue: TaskQueue) -> None:
    ids = {queue.submit_task("work", {}).unwrap() for _ in range(queue.max_queue_size)}
    with ThreadPoolExecutor(max_workers=8) as pool:
        claimed = list(
            pool.map(lambda _: queue.get_next_task([], 0, ["work"]).unwrap(), range(32))
        )
    assert sorted(task.task_id for task in claimed if task) == sorted(ids)


def test_cache_keys_use_builtin_string_semantics(queue: TaskQueue) -> None:
    class Name(str):
        def __eq__(self, other: object) -> bool:
            return super().__eq__(other)

        def encode(self, encoding: str = "utf-8", errors: str = "strict") -> bytes:
            return b"x"

    assert queue.get_next_task([], 0, ["mail"]).unwrap() is None
    task_id = queue.submit_task(Name("mail"), {}).unwrap()
    task = queue.get_next_task([], 0, [Name("mail")]).unwrap()
    assert task is not None and task.task_id == task_id
    assert type(task.task_type) is str
    assert queue.get_next_task([], 0, [Name("é" * 129)]).is_err()
    assert queue.get_next_task([], 0, [Name("é" * 128)]).unwrap() is None
