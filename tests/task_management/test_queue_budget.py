"""Service budget for polling a full queue with no eligible task type."""

import json
from time import perf_counter_ns

from maple.task_management.task_queue import TaskPriority, TaskQueue


def test_selective_poll_budget() -> None:
    queue = TaskQueue(max_queue_size=1000)
    queue.start()
    try:
        ids = [queue.submit_task("bulk", {"index": i}).unwrap() for i in range(1000)]
        samples = []
        for _ in range(101):
            start = perf_counter_ns()
            found = queue.get_next_task(task_types=["urgent"], timeout_seconds=0)
            samples.append(perf_counter_ns() - start)
            assert found.unwrap() is None
        cold, warm = samples[0], sorted(samples[1:])
        print(
            json.dumps(
                {
                    "backlog": len(ids),
                    "cold_ns": cold,
                    "warm_p50_ns": warm[49],
                    "warm_p95_ns": warm[94],
                    "warm_p99_ns": warm[98],
                    "warm_polls_per_second": 100_000_000_000 // max(sum(warm), 1),
                },
                sort_keys=True,
            )
        )
        assert warm[94] < 10_000_000
        assert queue.submit_task("urgent", {}, TaskPriority.CRITICAL).is_err()
        queue.cancel_task(ids[0]).unwrap()
        expected = queue.submit_task("urgent", {}, TaskPriority.CRITICAL).unwrap()
        actual = queue.get_next_task(timeout_seconds=0).unwrap()
        assert actual is not None and actual.task_id == expected
    finally:
        queue.stop()
