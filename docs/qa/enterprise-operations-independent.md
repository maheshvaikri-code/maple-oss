# Independent G5 QA · enterprise operations

**Focused local verdict — PASS at 8701628** on Darwin arm64, Python 3.12.16, 2026-12-26. The initial review covered 5bea4cd through f8d03f5. The retest includes the test rename, shared state validation at aff00f0 and SQLite corrections at 8701628. Scope follows the [brief](../briefs/enterprise-operations.md) and [ADR 218](../adr/218-enterprise-operations.md).

## Regression evidence

Ran `python -m pytest -o addopts= -q tests/operations` with the durable lab environment and the repository and apps/maple-web on PYTHONPATH. Selected summary lines from the initial run and two consecutive final runs follow. Pytest-asyncio also warned about unset asyncio_default_fixture_loop_scope.

```text
49 passed in 1.10s
52 passed in 1.17s
52 passed in 1.06s
```

| Brief | Executed checks | Result |
| --- | --- | --- |
| 1, 2 | Real loopback Run, Designer and Web calls, spoofed request ID, invalid credentials, nested trace propagation, post-dispatch timeout and Connect failure | Generated IDs matched records. Rejected calls avoided dispatch. Uncertain outcomes ran once without a retry recommendation. |
| 3 | Three-process weighted contention, restart, clock reversal, saturation, partial transactions, missing and replaced files, lock contention | Eight admissions at weight two under a budget of 17. Silent metadata fault fixed and verified below. |
| 4 | 500 concurrent exports with failing callbacks, retention, exact rotation boundary and OpenTelemetry API with a mock tracer | Counters, correlation and bounded history passed. An additional SDK probe stopped at `ModuleNotFoundError: No module named 'opentelemetry.sdk'`. No live exporter qualification. |
| 5 | Concurrent drain, dependency recovery, lock release and post-drain rejection | Closed to new work during drain. No leaked slots in failure tests. |
| 6, 7 | Fractional targets, exhausted budgets, severity, escalation, empty and unmatched snapshots, malformed inputs, HTML filtering and Observe replay | Assertions passed, including preservation of overall totals during lookup. |
| 8 | Loopback HTTP, local failures and contention | Focused pass. Full legacy suite and live local PostgreSQL evidence belong to the coordinating run. Security review is separate. Remote trials and production release remain unqualified. |

## Blocking finding resolved

At second 59, initialize a SQLite quota with actor limit one and a 60-second window. Install a BEFORE UPDATE ON state trigger with SELECT RAISE(IGNORE). Advance the patched clock to second 60 and invoke Boundary.call three times for the same actor. At f8d03f5, each call reopened the window and dispatched work. The initial probe printed

```text
dispatches [0, 1, 2] state [(59, 0)]
```

At 8701628 the identical probe printed

```text
503
503
503
dispatches [] state [(59, 0)]
```

The new test_silent_metadata_failure_rolls_back cases also verified the prior usage and metadata after ignored cardinality, clock and expiry writes.

## Additional probes at 8701628

Ran SharedQuota.consume against a simulated transaction callback with a malformed usage entry, requesting actor one. Each case raised QuotaError. This isolates validation from database transport.

```text
{'actor/other': -1} closed
{'actor/one': 0} closed
{'foreign/X': 1} closed
{'actor/other': 'broken'} closed
```

Held BEGIN IMMEDIATE on a temporary budget while calling Designer over loopback. Released the lock, repeated the editor request twice, drained and tried the auditor. No tokens appeared in captured JSON lines. Ran python -m maple.operations with --format check against valid repeated rows and padded JSON lines. The last column below for records and bytes is the process exit code.

```text
locked 503 MAPLE_UNAVAILABLE
recovered / saturated / drained 200 429 503
records 9999 0
records 10000 0
records 10001 2
bytes 1023 0
bytes 1024 0
bytes 1025 2
```
