# Local saturation and timer fairness · 2026-12-23

[Release targets](../plans/durable-runtime.md) · [Sweep](../../benchmarks/durable_saturation.py) · [Receipt oracle](../../benchmarks/durable_load.py)

**The 25/s reference passed in four trials.** Across both clusters 24,960
distinct synthetic submissions reconciled, with zero missed submissions,
retries or duplicate IDs. At 110/s p99 start delay stayed between 61 and
101 ms. All four 140/s trials exceeded the two-second start threshold,
and all four 170/s trials exceeded five seconds. The observed transition
falls between 110 and 140/s for these short runs.

The highest per-trial receipt p95 was 8.176 ms. At 140 and 170 submissions/s it stayed below 6 ms. Alert on
eligible age and queue depth as well as submission latency. The 170/s
profile peaked at 608 sampled active runs and took up to 6.856 seconds
to drain. Size a deployment using its own workload and sustained tests.

## Reproduce

Run from the checkout as an unprivileged user with the durable extra and
PostgreSQL 17 initdb, pg_ctl and postgres on PATH.

```sh
python -m benchmarks.durable_saturation
```

The sweep starts its own private Unix-only PostgreSQL cluster under /tmp.
It leaves the stopped cluster, per-trial JSONL and separate SQLite ledgers
inside the printed directory. Each trial uses a new workspace and a child
process with only the lab database settings. The default 40 GiB free-space
reserve is checked on the volume holding both the cluster and the ledgers.
The command exits unsuccessfully for an accounting error, a timer fairness
failure or a missed reference target. It reports overload above the reference
rate so that both directions of the sweep can complete.

## Method and limits

Apple M6, 12 logical CPUs, 16 GiB, Darwin arm64, Python 3.12.16, pg8000
1.31.8 and PostgreSQL 17.12. The database occupied 8,189,619 bytes before
the timer probe. Fsync, full-page writes and synchronous commit were enabled.
A separate 25/s endurance run on the same host and other local activity
shared CPU and storage during this experiment.

* Offer 25, 75, 110, 140 and 170 submissions/s for 12 seconds each, then
  reverse the order. Drain and reconcile before starting each next trial.
  A single paced submitter sends deterministic 4 KiB JSON strings with no
  random seed. Eight worker threads each sleep 50 ms per pure action. The
  idealized ceiling from handler time alone is 160/s. Database, polling and
  scheduler time further reduce capacity.
* Compare every acknowledged ID, key, terminal result and action output
  against a SQLite ledger. Verify all tasks used generation one. Require no
  live registrations after drain. Worker counts show participation by
  agent ID. Equal assignment is not guaranteed.
* Receipt time measures the submission call, excluding pacing. Start time
  measures database availability to initial claim. It excludes the claim
  response and pre-handler renewal. Percentiles use nearest rank. A late
  submitter can catch up within a trial. Scheduled requests remaining at
  the deadline count as missed. Active runs include running work and are
  sampled every two seconds. Peaks between samples can be higher.
* The 25/s gate requires zero misses, p95 receipt below 250 ms and p99
  ready-to-claim below 2,000 ms. Apply those thresholds to higher rates for
  comparison only. Throughput counts successes divided by the complete
  submission and drain interval. Drain includes up to 200 ms of poll delay.
  These short trials do not establish a sustained service objective.

## Timer and lock fairness

Submit 24 jobs with one-second delays to a separate workflow. Check that
immediate polling after the first submission does no work. After all timers
become due, hold a row lock on the oldest run. The worker must claim the
second run. Release the lock and require the original oldest run to be
claimed next, followed by the remaining jobs in order. Validate every
stored start time against its due time, all 24 outputs, and one generation
per action. This probes an available worker and a transient lock in one
queue. It does not bound starvation under continuous locking or establish
fairness across tenants or capabilities.

## Results

The load harness, database adapter, schema and worker matched the git
blobs in `64a1e18`. The first sweep pair printed its final server-stop
marker but the shell wrapper then failed on a read-only zsh variable.
After correcting the wrapper and reformatting the server settings query,
the benchmark was run directly on a second empty cluster. Both sets of
measurements are retained.

### First cluster

| Sweep | Offered/s | Submitted | Missed | Receipt p95 ms | Start p99 ms | Peak active (sampled) | Drain s | Completed/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Up | 25 | 300 | 0 | 4.948 | 48.971 | 3 | 0.205 | 24.581 |
| Up | 75 | 900 | 0 | 5.213 | 48.826 | 8 | 0.209 | 73.715 |
| Up | 110 | 1320 | 0 | 5.583 | 94.704 | 9 | 0.209 | 108.110 |
| Up | 140 | 1680 | 0 | 5.150 | 2019.370 | 215 | 2.256 | 117.837 |
| Up | 170 | 2040 | 0 | 5.532 | 5763.982 | 568 | 5.961 | 113.579 |
| Down | 170 | 2040 | 0 | 4.851 | 5714.822 | 556 | 5.953 | 113.632 |
| Down | 140 | 1680 | 0 | 5.227 | 2519.167 | 251 | 2.667 | 114.543 |
| Down | 110 | 1320 | 0 | 7.932 | 60.902 | 12 | 0.209 | 108.114 |
| Down | 75 | 900 | 0 | 8.176 | 38.251 | 6 | 0.210 | 73.708 |
| Down | 25 | 300 | 0 | 7.015 | 48.681 | 3 | 0.207 | 24.572 |

### Second cluster

| Sweep | Offered/s | Submitted | Missed | Receipt p95 ms | Start p99 ms | Peak active (sampled) | Drain s | Completed/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Up | 25 | 300 | 0 | 4.593 | 45.382 | 3 | 0.207 | 24.572 |
| Up | 75 | 900 | 0 | 4.962 | 44.031 | 7 | 0.207 | 73.716 |
| Up | 110 | 1320 | 0 | 4.884 | 100.514 | 11 | 0.205 | 108.107 |
| Up | 140 | 1680 | 0 | 5.381 | 2308.943 | 246 | 2.495 | 115.900 |
| Up | 170 | 2040 | 0 | 4.916 | 6223.015 | 566 | 6.431 | 110.676 |
| Down | 170 | 2040 | 0 | 4.940 | 6648.217 | 608 | 6.856 | 108.185 |
| Down | 140 | 1680 | 0 | 4.985 | 3013.145 | 284 | 3.298 | 109.815 |
| Down | 110 | 1320 | 0 | 5.238 | 83.764 | 11 | 0.207 | 108.123 |
| Down | 75 | 900 | 0 | 5.009 | 43.476 | 6 | 0.214 | 73.661 |
| Down | 25 | 300 | 0 | 5.292 | 44.387 | 3 | 0.212 | 24.554 |

## Verification and raw output

The second benchmark exited 0. Both runs completed their timer checks,
all ten load trials and server shutdown. After shutdown a separate read of
the 20 SQLite files checked integrity, distinct IDs across both clusters,
non-negative durations, and recomputed p50/p95/p99 using nearest rank.
The independent checks matched the benchmark output. All eight workers
participated in each trial. The 48 timer checks are excluded from the
submission count above.

Black, isort, Flake8 with the repository's 88-column limit, and strict
mypy with silent imports passed after reformatting a long SQL line. The
benchmark is a manual experiment. Higher-rate latency misses are visible
in the reports and do not fail the 25/s gate.

First cluster

```text
private saturation lab retained at /tmp/maple-saturation-ueiqxjfg
17.12 8189619 ['on', 'on', 'on', '']
{"timer_order": [1, 0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23], "validated": 24}
{"trial": 1, "rate": 25, "submitted": 300, "missed": 0, "peak_sampled_active": 3, "per_worker": [42, 35, 35, 32, 41, 42, 36, 37], "receipt_ms": {"p50": 3.429, "p95": 4.948, "p99": 6.314}, "start_ms": {"p50": 12.636, "p95": 40.56, "p99": 48.971}, "drain_seconds": 0.205, "throughput": 24.581, "within_target": true}
{"trial": 1, "rate": 75, "submitted": 900, "missed": 0, "peak_sampled_active": 8, "per_worker": [119, 108, 117, 113, 112, 109, 113, 109], "receipt_ms": {"p50": 3.606, "p95": 5.213, "p99": 6.869}, "start_ms": {"p50": 13.947, "p95": 37.237, "p99": 48.826}, "drain_seconds": 0.209, "throughput": 73.715, "within_target": true}
{"trial": 1, "rate": 110, "submitted": 1320, "missed": 0, "peak_sampled_active": 9, "per_worker": [166, 173, 163, 170, 163, 159, 167, 159], "receipt_ms": {"p50": 3.889, "p95": 5.583, "p99": 8.013}, "start_ms": {"p50": 17.248, "p95": 61.131, "p99": 94.704}, "drain_seconds": 0.209, "throughput": 108.11, "within_target": true}
{"trial": 1, "rate": 140, "submitted": 1680, "missed": 0, "peak_sampled_active": 215, "per_worker": [210, 213, 212, 210, 206, 211, 210, 208], "receipt_ms": {"p50": 3.62, "p95": 5.15, "p99": 6.327}, "start_ms": {"p50": 1103.694, "p95": 1960.055, "p99": 2019.37}, "drain_seconds": 2.256, "throughput": 117.837, "within_target": false}
{"trial": 1, "rate": 170, "submitted": 2040, "missed": 0, "peak_sampled_active": 568, "per_worker": [259, 257, 256, 257, 257, 257, 246, 251], "receipt_ms": {"p50": 3.754, "p95": 5.532, "p99": 7.961}, "start_ms": {"p50": 2876.322, "p95": 5551.257, "p99": 5763.982}, "drain_seconds": 5.961, "throughput": 113.579, "within_target": false}
{"trial": 2, "rate": 170, "submitted": 2040, "missed": 0, "peak_sampled_active": 556, "per_worker": [254, 250, 257, 255, 251, 253, 259, 261], "receipt_ms": {"p50": 3.58, "p95": 4.851, "p99": 6.026}, "start_ms": {"p50": 2879.494, "p95": 5532.186, "p99": 5714.822}, "drain_seconds": 5.953, "throughput": 113.632, "within_target": false}
{"trial": 2, "rate": 140, "submitted": 1680, "missed": 0, "peak_sampled_active": 251, "per_worker": [209, 207, 213, 219, 206, 206, 210, 210], "receipt_ms": {"p50": 3.883, "p95": 5.227, "p99": 6.611}, "start_ms": {"p50": 1261.784, "p95": 2442.386, "p99": 2519.167}, "drain_seconds": 2.667, "throughput": 114.543, "within_target": false}
{"trial": 2, "rate": 110, "submitted": 1320, "missed": 0, "peak_sampled_active": 12, "per_worker": [161, 161, 168, 162, 170, 171, 163, 164], "receipt_ms": {"p50": 4.664, "p95": 7.932, "p99": 9.894}, "start_ms": {"p50": 20.415, "p95": 41.202, "p99": 60.902}, "drain_seconds": 0.209, "throughput": 108.114, "within_target": true}
{"trial": 2, "rate": 75, "submitted": 900, "missed": 0, "peak_sampled_active": 6, "per_worker": [118, 121, 116, 106, 101, 112, 130, 96], "receipt_ms": {"p50": 4.721, "p95": 8.176, "p99": 10.471}, "start_ms": {"p50": 10.394, "p95": 27.2, "p99": 38.251}, "drain_seconds": 0.21, "throughput": 73.708, "within_target": true}
{"trial": 2, "rate": 25, "submitted": 300, "missed": 0, "peak_sampled_active": 3, "per_worker": [44, 33, 38, 36, 43, 36, 39, 31], "receipt_ms": {"p50": 4.514, "p95": 7.015, "p99": 8.68}, "start_ms": {"p50": 10.663, "p95": 39.572, "p99": 48.681}, "drain_seconds": 0.207, "throughput": 24.572, "within_target": true}
server stopped
```

Second cluster

```text
private saturation lab retained at /tmp/maple-saturation-t43hnvjv
17.12 8189619 ['on', 'on', 'on', '']
{"timer_order": [1, 0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23], "validated": 24}
{"trial": 1, "rate": 25, "submitted": 300, "missed": 0, "peak_sampled_active": 3, "per_worker": [35, 36, 43, 31, 48, 38, 33, 36], "receipt_ms": {"p50": 3.503, "p95": 4.593, "p99": 5.496}, "start_ms": {"p50": 13.235, "p95": 39.213, "p99": 45.382}, "drain_seconds": 0.207, "throughput": 24.572, "within_target": true}
{"trial": 1, "rate": 75, "submitted": 900, "missed": 0, "peak_sampled_active": 7, "per_worker": [107, 103, 117, 115, 100, 122, 111, 125], "receipt_ms": {"p50": 3.554, "p95": 4.962, "p99": 6.29}, "start_ms": {"p50": 13.3, "p95": 34.051, "p99": 44.031}, "drain_seconds": 0.207, "throughput": 73.716, "within_target": true}
{"trial": 1, "rate": 110, "submitted": 1320, "missed": 0, "peak_sampled_active": 11, "per_worker": [166, 167, 166, 158, 164, 166, 169, 164], "receipt_ms": {"p50": 3.502, "p95": 4.884, "p99": 6.083}, "start_ms": {"p50": 20.526, "p95": 69.632, "p99": 100.514}, "drain_seconds": 0.205, "throughput": 108.107, "within_target": true}
{"trial": 1, "rate": 140, "submitted": 1680, "missed": 0, "peak_sampled_active": 246, "per_worker": [206, 203, 210, 214, 211, 214, 213, 209], "receipt_ms": {"p50": 3.592, "p95": 5.381, "p99": 7.381}, "start_ms": {"p50": 1076.615, "p95": 2222.531, "p99": 2308.943}, "drain_seconds": 2.495, "throughput": 115.9, "within_target": false}
{"trial": 1, "rate": 170, "submitted": 2040, "missed": 0, "peak_sampled_active": 566, "per_worker": [261, 255, 250, 258, 249, 255, 256, 256], "receipt_ms": {"p50": 3.555, "p95": 4.916, "p99": 6.037}, "start_ms": {"p50": 2875.976, "p95": 5984.57, "p99": 6223.015}, "drain_seconds": 6.431, "throughput": 110.676, "within_target": false}
{"trial": 2, "rate": 170, "submitted": 2040, "missed": 0, "peak_sampled_active": 608, "per_worker": [270, 252, 245, 255, 257, 252, 245, 264], "receipt_ms": {"p50": 3.545, "p95": 4.94, "p99": 6.034}, "start_ms": {"p50": 3252.712, "p95": 6416.013, "p99": 6648.217}, "drain_seconds": 6.856, "throughput": 108.185, "within_target": false}
{"trial": 2, "rate": 140, "submitted": 1680, "missed": 0, "peak_sampled_active": 284, "per_worker": [215, 201, 214, 208, 213, 207, 207, 215], "receipt_ms": {"p50": 3.58, "p95": 4.985, "p99": 6.097}, "start_ms": {"p50": 1410.962, "p95": 2879.332, "p99": 3013.145}, "drain_seconds": 3.298, "throughput": 109.815, "within_target": false}
{"trial": 2, "rate": 110, "submitted": 1320, "missed": 0, "peak_sampled_active": 11, "per_worker": [171, 167, 157, 163, 170, 159, 166, 167], "receipt_ms": {"p50": 3.609, "p95": 5.238, "p99": 6.101}, "start_ms": {"p50": 18.101, "p95": 55.903, "p99": 83.764}, "drain_seconds": 0.207, "throughput": 108.123, "within_target": true}
{"trial": 2, "rate": 75, "submitted": 900, "missed": 0, "peak_sampled_active": 6, "per_worker": [110, 106, 127, 119, 106, 108, 102, 122], "receipt_ms": {"p50": 3.678, "p95": 5.009, "p99": 5.998}, "start_ms": {"p50": 11.11, "p95": 29.358, "p99": 43.476}, "drain_seconds": 0.214, "throughput": 73.661, "within_target": true}
{"trial": 2, "rate": 25, "submitted": 300, "missed": 0, "peak_sampled_active": 3, "per_worker": [39, 44, 39, 29, 32, 37, 43, 37], "receipt_ms": {"p50": 3.929, "p95": 5.292, "p99": 7.761}, "start_ms": {"p50": 12.743, "p95": 37.952, "p99": 44.387}, "drain_seconds": 0.212, "throughput": 24.554, "within_target": true}
server stopped
```
