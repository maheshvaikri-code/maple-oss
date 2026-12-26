# Capacity · independent G5 QA

QA Engineer, 2026-12-26. Local Python 3.12.16. Scope covers c45b2a2..8361aa2 and the queue regression below. The central run owns PostgreSQL, the two-process workload, the full suite and comparative measurements. Security review is separate.

## Initial candidate

The targeted run at 8361aa2 covered queue bounds, FIFO, selective wakeup, retry failure, tenant isolation and release, rate and health interactions, simulated driver failures, session ownership and CI evidence validation.

```text
/tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q -m 'not durable' tests/task_management/test_queue_{budget,capacity}.py tests/operations/test_tenant_capacity.py tests/durable/test_connection_capacity.py tests/test_engineering_evidence.py
68 passed, 2 deselected in 4.10s
```

The two deselections are PostgreSQL integration tests. A separate run of test_queue_budget.py with -s recorded 100 warmed misses against 1,000 tasks. The local p95 was below the 10 ms budget.

```text
{"backlog": 1000, "cold_ns": 759917, "warm_p50_ns": 1042, "warm_p95_ns": 1208, "warm_p99_ns": 2416, "warm_polls_per_second": 893152}
1 passed in 0.01s
```

**Initial verdict — fail, returned to G3.** Criterion 1. A str subclass with __hash__ set to None caused submit_task to raise after recording a task. Printing the exception, task count and queued count showed a stranded task. A 257-character ASCII str subclass whose encode returned one byte bypassed validation. Printing is_err() and the longest cached name showed the overflow.

```text
TypeError unhashable type: 'Name' 1 0
False 257
```

The added regression failed against the original queue implementation.

```text
FAILED tests/task_management/test_queue_capacity.py::test_cache_keys_use_builtin_string_semantics
1 failed in 0.03s
```

## Reverification at beed5f0

**QA verdict — pass for targeted local engineering.** The same targeted command picked up the new regression, including 256- and 258-byte Unicode filters. Both independent probes also passed. The first printed the cold miss, then stored count, queued count, matching claim and remaining queued count. The last three lines give ASCII length, rejection and maximum cached length with the overridden encoder.

```text
69 passed, 2 deselected in 3.88s
```

```text
None
1 1 True 0
255 False 255
256 False 256
257 True 256
```

No remaining findings in this scope. Criteria 3 and 4 still require the central live database evidence. Criterion 5 requires the central comparison and rollback documentation. The local test environment also emitted a pytest-asyncio deprecation warning for the unset default fixture loop scope.
