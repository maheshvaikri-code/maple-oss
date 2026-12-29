# Phase 43 · Local performance qualification

28 December 2026. Darwin arm64, 12 logical CPUs, 16 GiB RAM, CPython 3.12.16, MAPLE 2.2.0 on base 0c6bb307. Shared development host. Ran the two [benchmark commands](../workflow-benchmarks.md) sequentially before the full regression suite. No production jobs or customer data. Other host activity was uncontrolled.

## Invoice matrix

[All 18 samples](workflow-benchmarks-invoices.json). Each row shows the median of six independent batch statistics and the largest resident memory high-water mark. CPU time covers the entire measured 1,000-invoice exercise per process.

| Threads | Workflows/s | p50 µs | p95 µs | p99 µs | CPU ms | Peak MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 26,929 | 36.31 | 39.79 | 57.65 | 37.795 | 42.17 |
| 4 | 26,862 | 36.46 | 39.02 | 57.02 | 38.042 | 41.80 |
| 8 | 26,686 | 36.60 | 39.98 | 50.85 | 38.543 | 41.69 |

Throughput varied by less than 1% across medians. Adding threads gave no clear throughput benefit here. This small CPU workload does not predict behavior with I/O, model calls or process pools. An independent calculation checked sample counts, rotation, percentile order, elapsed-time denominators, peaks and medians.

~~~text
checked 18 samples, 18000 measured workflows, 1800 warmups
~~~

## Keyed ticket recovery

Used PostgreSQL 17.12 and Temporal CLI 1.11.0 (server 1.33.0, SDK 1.38.0) with the [original fixture and toolchain](durable-temporal.md). Rechecked the pinned release archive digest and compared the extracted executable to the installed comparator binary. Ran in a clean environment with a private home and loopback services. Each engine received a fresh database and synthetic provider ledger.

The first run exposed native service banners on stdout, including local paths. Discarded that output, added native file descriptor regression coverage and repeated the drill. The next run verified the output fix. Bandit flagged the explicit temporary root, so the final run uses the system temporary directory policy with private subdirectories. Only the final implementation contributes to the table. Verified each SQLite ledger separately in read-only mode and checked for stale PostgreSQL PID files.

[Raw timings](workflow-benchmarks-recovery.json). All times below are seconds. Individual observations have millisecond resolution. Medians average the two middle values.

| First engine | MAPLE setup | Temporal setup | MAPLE recovery | Temporal recovery |
| --- | ---: | ---: | ---: | ---: |
| MAPLE | 0.515 | 0.139 | 1.036 | 2.014 |
| Temporal | 0.508 | 0.105 | 1.039 | 2.023 |
| MAPLE | 0.503 | 0.106 | 1.043 | 2.011 |
| Temporal | 0.504 | 0.106 | 1.035 | 2.013 |
| Median | 0.506 | 0.106 | 1.0375 | 2.0135 |

~~~text
pairs=4 ledgers=8 calls=16 updates=8 stopped_postgres=4 medians=verified
~~~

The first pair's Temporal server logged two queue reader errors with “shard status unknown” on stderr. The cause was not established. All eight results and ledger audits passed. Preserve the diagnostics for investigation before using these timings for a purchasing decision. Temporal setup was shorter and MAPLE recovered sooner in this configuration. The different databases, retry policies, result polling and small sample prevent a general ranking.

## Verification history

Ran the invoice matrix, paired recovery, enterprise load, durable workflow and acceptance tests twice. The alternate environment exercised serialization with protobuf and broker configuration without the NATS driver. The existing pytest-asyncio fixture scope warning remains. Black, isort, Flake8 and mypy covered changed Python files. Bandit at medium severity and above found no remaining issues in either driver.

~~~text
93 passed in 0.31s
93 passed in 0.43s
51 passed in 0.35s
5 files would be left unchanged.
0
Success: no issues found in 5 source files
All 239 files have proper license headers
README has all 5 required sections
Secret scan clean across 6 commit(s).
~~~

Full suite at 91a109c5 with harness drill, private PostgreSQL socket and loopback NATS. Both services stopped after the run. Two transport cases lack the relevant enforcement capability. The alternate environment covered the other five skips.

~~~text
..............................................                           [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6874 passed, 7 skipped, 5 subtests passed in 418.93s (0:06:58)
~~~

## Hosted handoff correction

The first [hosted durable job](https://github.com/maheshvaikri-code/maple-oss/actions/runs/52451758780/job/162259334591) completed the Linux invoice matrix. A later PostgreSQL gateway test timed out while attempting takeover. The log showed a Busy response followed by a local timeout. It did not contain the exact database observation timestamp, so the precise runner timing remains unconfirmed.

~~~text
FAILED tests/durable/test_regional_gateway.py::test_handoff_rejects_wrong_or_replayed_reservations - TimeoutError: No gateway lease available
~~~

A deterministic clock reproduced a gap between observing a busy lease and receiving that response after the polling deadline. The gateway now bases the final check on when a request starts. It performs at most one acquisition beginning at or after the deadline, without further sleeps. Database latency can extend total wall time. The database decides expiry and authorization on every attempt. No changes to lease duration, validation, replay assertions or public runtime.

Before and after the correction, then the isolated disposable PostgreSQL and gateway tests together.

~~~text
3 failed, 3 deselected in 0.04s
6 passed in 0.30s
8 passed in 8.79s
~~~

Full regression with the same harness and services after acc444d7.

~~~text
6877 passed, 7 skipped, 5 subtests passed in 396.19s (0:06:36)
~~~
