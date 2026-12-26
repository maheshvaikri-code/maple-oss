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

## Approved keyword arguments at 18a1fd6

**Incremental verdict — pass for local engineering.** Tested the public tenant limiter, existing boundary and pool behavior, and rejection of invalid public connection limits. The two-process test now passes connection_limit directly to run_pool. Its PostgreSQL execution remains with the central lab.

```text
/tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/operations/test_{boundary,tenant_capacity}.py tests/durable/test_pool.py tests/durable/test_capacity_burst.py::test_public_pool_refuses_invalid_limit
50 passed in 0.54s
```

An independent probe inspected both signatures and dispatched at cost 2**31−1 with tenant_capacity omitted, explicitly None and set to the maximum valid limit. A single worker stub then registered, polled once and withdrew using the real run_pool with a simulated driver. Each final row gives options, sessions opened, commits and closes. Both opt-in endpoints reused a single session through withdrawal. Omission and None preserved fresh connections.

```text
tenant_capacity KEYWORD_ONLY None
connection_limit KEYWORD_ONLY None
42
42
42
{} 3 3 3
{'connection_limit': None} 3 3 3
{'connection_limit': 1} 1 3 1
{'connection_limit': 32} 1 3 1
```

## Final delta at d9989a6

**QA verdict — pass for targeted local engineering.** No remaining references to the removed private factory in maple or tests. The public constructor rejects False, 1, a string and a mapping as capacity objects. TenantCapacity rejects None as a limit. Boundary accepts omission and explicit None. Executed the Python example from docs/capacity.md, including the 429 response, independent green tenant and subsequent full blue admission.

Repeated the public API command above, then the original focused command. They overlap in tenant coverage. The same two PostgreSQL cases remain with the central lab.

```text
53 passed in 0.55s
73 passed, 2 deselected in 3.63s
tenant example passed
```
