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
