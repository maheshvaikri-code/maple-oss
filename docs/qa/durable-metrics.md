# Durable worker metrics · 2026-12-23

[Operational targets](../plans/durable-runtime.md) · [Metrics exporter](../adr/162-metrics-export-without-a-dependency.md)

## Collect

Give each worker process a MetricsRegistry. Register
`worker.get_statistics` under the subsystem name `durable_worker`. Export
with `render_prometheus(registry)` through the host's protected monitoring
endpoint. Multiple workers sharing a registry require distinct, bounded
series such as fixed pool slots. Avoid run IDs, worker UUIDs, task IDs and
arbitrary exception strings in labels.

Scrapes copy ten local numbers under a short lock and issue no database
queries. The worker lifetime determines the counter lifetime, including
across context manager reentry. Process crashes can lose unsampled increments.
For independent workspace state register the operator client's
`get_statistics` under `durable`. Its gauges come directly from PostgreSQL.

| Worker metric suffix | Meaning |
| --- | --- |
| claim_polls_total | Completed claim calls including errors and empty polls |
| claim_errors_total | Claim calls that raised |
| claims_total | Polls that returned a task, including one subsequently fenced |
| claim_latency_seconds | Latest claim call duration including the database round trip |
| claim_latency_seconds_total | Sum of claim call durations |
| lease_losses_total | Claims abandoned after a local deadline or registration or renewal failure, plus explicitly stale completions |
| stale_owner_refusals_total | Task claim, renewal or finish calls refused as stale by the authority |
| recovery_starts_total | Dispatches reclaiming an expired lease with timing information |
| recovery_start_seconds | Latest measured interval from previous lease expiry to replacement dispatch |
| recovery_start_seconds_total | Sum of those measured recovery intervals |

Totals export as Prometheus counters. Other values are latest-sample gauges
initially zero. Divide increases of the duration counters by increases of
the matching poll or recovery counts for interval means when counts are
positive. Use the [failover benchmark](durable-failover.md) for percentiles.

The database measures expiry through reclaim. The worker adds local monotonic
time from receipt of the claim through the pre-dispatch fence check. This
estimate excludes the original lease duration, response transit and final
call overhead. Older authorities can omit the timing field. Ordinary delayed
retries do not enter recovery totals. Local deadline refusal increments loss
without a stale database error. A failed renewal abandons ownership even
when the database is unreachable. A missing completion reply leaves the
outcome unknown and alone cannot establish lease loss.

## Verification

Python 3.12.16 on Darwin arm64, private PostgreSQL 17 Unix socket. A fixture
moved the prior lease expiry two seconds into the past, then a second worker
reclaimed and finished the step. Unit tests covered exact monotonic durations,
scraping from the handler, empty and failed polls, failed heartbeat and stale
completion, a lost completion reply, deadline refusal and missing or malformed
timing data. The first new cases failed on the missing get_statistics method.
After implementation, mypy found object arithmetic without type narrowing.
The duration guard now accepts only bounded numeric values. Black, isort,
Flake8 and mypy passed on the two Python files. The server stopped on exit.
pytest-asyncio emitted an unset default fixture-loop-scope warning.

```text
$ python -m pytest tests/durable/test_worker.py tests/durable/test_stats.py -o addopts= -q --tb=short -rs
40 passed in 1.01s
$ python -m pytest tests/durable tests/test_durable_workflow.py -o addopts= -q --tb=short -rs
162 passed in 10.63s
```
