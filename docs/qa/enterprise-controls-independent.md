# Independent enterprise controls QA

G5 · 2026-12-24 · Darwin arm64 · Python 3.12.16 · PostgreSQL 17.12 · NATS 2.10.29

I tested the six [plan criteria](../plans/enterprise-controls.md) locally on
synthetic data. The initial build was `eb95032` against `5688bb1`.
Full regression and security review have separate owners. No hosted run,
production authority, external provider or independent site was exercised.

## Focused regression

Run the following against a fresh disposable PostgreSQL cluster with a private
socket and the durable test variables enabled. I ran the live drills in parallel
with this suite using separate temporary directories.

```sh
python -m pytest -o addopts= -q --tb=short tests/durable/test_{conditional,custody,failover,rollback}.py tests/broker/test_fleet_rotation.py tests/monitoring/test_resume.py tests/test_durable_workflow.py
python -m tools.durable_failover_drill
python -m tools.fleet_rotation_drill
python -m tools.durable_rollback_drill --previous-cli /tmp/maple-route.hyogr4Zw/mac-arm64-py312/env/bin/maple
```

**Initial verdict · return to G3.** The rotation drill sampled the broker
log immediately after a client error. The failed test's retained log
contained both rejection entries by shutdown, at 16:15:54.479253 and
16:15:54.480822. The separate passing drill cannot clear this failure.
Require a bounded wait for exactly one new record and regression cases for
late, absent and extra entries.

```text
tools/fleet_rotation_drill.py:114: in retired_rejected
    raise RuntimeError(
E   RuntimeError: Missing TLS rejection at ('127.0.0.1', 65100)
1 failed, 86 passed in 1.15s
```

## Evidence by criterion

| Control | Local coverage |
|---|---|
| Failover | Live synchronous promotion, refusal of stale and reused requests, replacement receipt verification. A separate 12-thread barrier test injected a timeout at fence entry. Only one entrant reached the fence and none promoted. |
| Rotation | Both live scenarios, cancellation, timeouts, incomplete phase handling and duplicate endpoints. See the initial failure above. |
| Workflow | PostgreSQL exercised both routes, rejected changed replay and invalid persisted routes, and recovered after a separate SQLite provider commit. Three uncertain calls reused one task ID and required operator reconciliation. |
| Custody | POSIX archive verified gaps, wrong scope, tampering, interrupted hold, retry without replacement and policy change on final readback. |
| Streams | Live mTLS disconnect and reply, linked spans, conflicting replay, scope isolation, concurrent acknowledgements and interrupted SQLite writes. |
| Delivery | Local workflow tests and previous-CLI rollback on a private cluster. Hosted execution remains unverified. |

Selected initial live output follows. Asyncio also warned about SSL
`eof_received()` and pytest-asyncio warned about unset fixture loop scope.

```text
refused STALE_REQUEST
writer excluded, receipt and fork verified in 0.282s
refused AUTHORIZATION_CONSUMED
synchronous replacement verified, 1/1 results, all servers stopped
2 brokers rotated, 4 sessions evicted, 4 retired logins rejected, 2 fresh deliveries
stale trust on broker 2 detected, both brokers stopped
PostgreSQL 17 frozen with one completed and one queued run
negative control: receipt mismatch, keep workers stopped
MAPLE v2.3.0.dev0+ge40f6ea processed 1 then 0, both receipts, results and histories verified
worker rollback complete, authority stopped
```

Independent probes used one event per custody batch and round-tripped
UTF-8 chunks containing a NUL and multibyte characters. The last two
numbers on the concurrency line count fence attempts and promotions.

```text
route count [0, 1, 15, 16, 17] accepted [1, 15, 16]
route length [0, 1, 127, 128, 129] accepted [1, 127, 128]
WAL [0, 1, 18446744073709551614, 18446744073709551615, 18446744073709551616] accepted [1, 18446744073709551614, 18446744073709551615]
custody batches [0, 1, 127, 128, 129] accepted [1, 127, 128]
capacity [0, 1, 4095, 4096, 4097] accepted [1, 4095, 4096]
UTF8 bytes incl NUL [16383, 16384, 16385] accepted [16383, 16384]
Counter({'AUTHORIZATION_CONSUMED': 11, 'fence timeout': 1}) 1 0
```

## Corrected build · 0f97aa3

**Focused local QA passed.** The broker now waits up to one second for
exactly one additional rejection without repeating login. The regression
`test_rejection_requires_one_new_record` schedules a delayed write and
also checks missing and duplicate evidence. The rerun includes
`9bb191a` coverage for refusing unsupported hosts and malformed, duplicate
or oversized ledgers before consuming authority.

I repeated the four commands concurrently on fresh local state, then added
a second concurrent fleet drill for the second run. Both suites completed
with no skips. I also repeated the six boundary probes with the same results.
Selected output from both suites and the higher-load live drills follows.

```text
92 passed in 1.01s
92 passed in 1.08s
2 brokers rotated, 4 sessions evicted, 4 retired logins rejected, 2 fresh deliveries
stale trust on broker 2 detected, both brokers stopped
negative control: receipt mismatch, keep workers stopped
MAPLE v2.3.0.dev0+ge40f6ea processed 1 then 0, both receipts, results and histories verified
worker rollback complete, authority stopped
refused STALE_REQUEST
writer excluded, receipt and fork verified in 0.280s
refused AUTHORIZATION_CONSUMED
synchronous replacement verified, 1/1 results, all servers stopped
```
