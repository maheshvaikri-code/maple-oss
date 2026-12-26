# Phase 7 qualification · 2026-12-26

Local engineering candidate on feat/enterprise-capacity, base c45b2a2. Final runtime and tests at d9989a6. See the [brief](../briefs/capacity.md), [plan](../plans/capacity.md), [ADR](../adr/225-capacity.md), [operator guide](../capacity.md), [review](../reviews/capacity.md), [independent QA](capacity-independent.md) and [security review](capacity-security.md).

## Work history

- 274c2f7 through 95bea72 recorded the admission, cache, resource ownership and measurement contracts.
- 5c204f6, abc3931 and 5909fd6 implemented concurrent cost limits, queue reclamation and worker session ownership. ccdd756 and 8361aa2 added workload and CI checks.
- Independent reviewers reproduced unhashable string subclasses interrupting admission and custom encoders bypassing the filter byte limit. A new regression failed before beed5f0 normalized input prior to hashing or encoding. The original reproduction ended with the following output.

~~~text
E   TypeError: unhashable type: 'Name'
1 failed, 9 deselected in 0.04s
~~~

- The user approved two optional keywords, recorded in de1ba70. 336ff57 and 18a1fd6 exposed the public controls and switched the burst to run_pool directly. Default callers keep fresh transactions and no extra tenant ceiling. d9989a6 removed the transitional private factory. The operator example was exercised under Python 3.12 with and without optimization at ce7cd67.
- Development used local macOS, private socket-only PostgreSQL 17 clusters, local NATS, installed packages and Chrome. No requests to production infrastructure. Suite counts below overlap.

## Two-process burst

In a fresh disposable PostgreSQL lab, execute tests/durable/test_capacity_burst.py::test_two_process_capacity[fresh] then [pooled] with pytest -o addopts= -q -s. Reverse that order on alternate trials. The durable CI job provisions the disposable authority. Use no shared databases. Each case has its own random workspace, two independent worker identities, two slots per process and a barrier across four initial handlers. The pooled case uses connection_limit=2 per invocation.

Each case fills the 40-run workspace, rejects the extra submission, checks existing receipt replay, observes success and verifies each task, output, principal, claim count and withdrawal. The 60-second budget includes worker startup. Throughput divides 40 by the time from first submit to observing completion. Worker connection counts exclude the submitter, admin setup and monitoring. PostgreSQL event timestamps measure accepted-to-succeeded latency including queue time. Each percentile uses nearest rank over 40 runs, making p99 the slowest run. Reported medians summarize six trial statistics per mode. These short same-host tests ran alongside local regression jobs and cannot establish production SLOs.

| Median across trials | Fresh | Pooled |
| --- | ---: | ---: |
| Worker connections opened | 132 | 4 |
| Workflows per second | 65.42 | 75.98 |
| p50 milliseconds | 486.93 | 442.81 |
| p95 milliseconds | 493.03 | 478.04 |
| p99 milliseconds | 494.49 | 483.79 |

All 480 accepted workflows completed. The CI gates enforce the resource ceiling and correctness independently of any speedup. Raw paired output in execution order follows.

~~~text
{"accepted_to_succeeded_ms": {"p50": 500.378, "p95": 507.231, "p99": 508.919}, "connection_opens": {"maple_test_client": 55, "maple_test_worker": 78}, "elapsed_seconds": 0.6195, "mode": "fresh", "runs": 40, "runs_per_second": 64.57}
.{"accepted_to_succeeded_ms": {"p50": 451.244, "p95": 489.215, "p99": 494.753}, "connection_opens": {"maple_test_client": 2, "maple_test_worker": 2}, "elapsed_seconds": 0.5463, "mode": "pooled", "runs": 40, "runs_per_second": 73.22}
2 passed in 1.31s
{"accepted_to_succeeded_ms": {"p50": 445.833, "p95": 477.648, "p99": 483.294}, "connection_opens": {"maple_test_client": 2, "maple_test_worker": 2}, "elapsed_seconds": 0.5338, "mode": "pooled", "runs": 40, "runs_per_second": 74.94}
.{"accepted_to_succeeded_ms": {"p50": 479.853, "p95": 483.934, "p99": 484.991}, "connection_opens": {"maple_test_client": 63, "maple_test_worker": 69}, "elapsed_seconds": 0.6022, "mode": "fresh", "runs": 40, "runs_per_second": 66.43}
2 passed in 1.26s
{"accepted_to_succeeded_ms": {"p50": 480.013, "p95": 482.912, "p99": 483.998}, "connection_opens": {"maple_test_client": 66, "maple_test_worker": 66}, "elapsed_seconds": 0.5985, "mode": "fresh", "runs": 40, "runs_per_second": 66.83}
.{"accepted_to_succeeded_ms": {"p50": 429.277, "p95": 465.926, "p99": 472.585}, "connection_opens": {"maple_test_client": 2, "maple_test_worker": 2}, "elapsed_seconds": 0.5073, "mode": "pooled", "runs": 40, "runs_per_second": 78.85}
2 passed in 1.23s
{"accepted_to_succeeded_ms": {"p50": 439.783, "p95": 478.363, "p99": 483.914}, "connection_opens": {"maple_test_client": 2, "maple_test_worker": 2}, "elapsed_seconds": 0.5196, "mode": "pooled", "runs": 40, "runs_per_second": 76.98}
.{"accepted_to_succeeded_ms": {"p50": 486.337, "p95": 493.502, "p99": 495.84}, "connection_opens": {"maple_test_client": 72, "maple_test_worker": 60}, "elapsed_seconds": 0.614, "mode": "fresh", "runs": 40, "runs_per_second": 65.15}
2 passed in 1.26s
{"accepted_to_succeeded_ms": {"p50": 502.871, "p95": 520.038, "p99": 530.623}, "connection_opens": {"maple_test_client": 76, "maple_test_worker": 59}, "elapsed_seconds": 0.6472, "mode": "fresh", "runs": 40, "runs_per_second": 61.8}
.{"accepted_to_succeeded_ms": {"p50": 437.35, "p95": 477.714, "p99": 483.674}, "connection_opens": {"maple_test_client": 2, "maple_test_worker": 2}, "elapsed_seconds": 0.5093, "mode": "pooled", "runs": 40, "runs_per_second": 78.54}
2 passed in 1.29s
{"accepted_to_succeeded_ms": {"p50": 448.711, "p95": 489.113, "p99": 494.879}, "connection_opens": {"maple_test_client": 2, "maple_test_worker": 2}, "elapsed_seconds": 0.5336, "mode": "pooled", "runs": 40, "runs_per_second": 74.97}
.{"accepted_to_succeeded_ms": {"p50": 487.529, "p95": 492.563, "p99": 493.147}, "connection_opens": {"maple_test_client": 69, "maple_test_worker": 63}, "elapsed_seconds": 0.609, "mode": "fresh", "runs": 40, "runs_per_second": 65.69}
2 passed in 1.27s
~~~

## Selective polling

Same Python environment on clean archives of c45b2a2 and beed5f0. Fill 1,000 slots with bulk tasks, perform 101 zero-timeout urgent type misses, then cancel the first task and try one urgent submission. The queue implementation is unchanged at d9989a6. This measures repeated missing-type lookups. Capability mismatches still need eligibility checks. The CI benchmark separates the first cold lookup from 100 warm polls. A deterministic no-heap-read assertion protects against a performance regression even on fast hardware where the broad p95 budget alone would pass.

~~~text
miss p50 ms 0.64092 p95 ms 0.66079
after cancel False
miss p50 ms 0.00104 p95 ms 0.00117
after cancel True
{"backlog": 1000, "cold_ns": 724750, "warm_p50_ns": 1000, "warm_p95_ns": 1125, "warm_p99_ns": 1958, "warm_polls_per_second": 967351}
.
1 passed in 0.01s
~~~

## Validation

The PostgreSQL CI test selection ran on 18a1fd6. The only subsequent runtime change retired an unused private tenant factory. The capacity and evidence selections, Core checks, offline wheel and source build and installed application checks ran on d9989a6. Black, isort, Flake8 and mypy checked Core and the changed Python files. Bandit checked Core at medium severity. The tool-side XML finding and offline dependency limits are described in the security report. No new dependencies.

~~~text
911 passed in 41.24s
durable: 911 distinct passing tests
26 passed in 0.14s
capacity: 26 distinct passing tests
55 passed in 4.32s
All 226 files have proper license headers
All done! ✨ 🍰 ✨
226 files would be left unchanged.
0
Success: no issues found in 226 source files
CHECKS_OK
Success: no issues found in 12 source files
Distribution secret scan clean for wheel and source archive.
No broken requirements found.
96 passed in 3.80s
applications: 96 distinct passing tests
ℹ tests 105
ℹ pass 105
ℹ fail 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ tests 5
ℹ pass 5
ℹ fail 0
Designer browser walk passed
Ran 94 tests in 1.392s

OK (skipped=2)
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
~~~

The two optional Web database cases were then enabled with MAPLE_TEST_WEB_PG=1 on a separate disposable cluster. Output follows.

~~~text
Ran 94 tests in 1.527s

OK
~~~

## Core history

Each run used a clean source archive, a disposable PostgreSQL cluster with a private Unix socket, local NATS and the Harness drill. Command was python -m pytest -q -o addopts= -rs with short tracebacks and a JUnit report. The pytest-asyncio warning about the unset default fixture loop scope remains. Earlier runs at 8361aa2, beed5f0 and 18a1fd6 precede the final d9989a6 result below.

~~~text
5549 passed, 7 skipped, 5 subtests passed in 306.73s (0:05:06)
5550 passed, 7 skipped, 5 subtests passed in 299.36s (0:04:59)
5554 passed, 7 skipped, 5 subtests passed in 303.63s (0:05:03)
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5557 passed, 7 skipped, 5 subtests passed in 292.59s (0:04:52)
~~~
