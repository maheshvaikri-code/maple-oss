# Agent pools G4 review

Code Reviewer · 2026-12-23 · `7e64483..1861e8a`

Reviewed the [brief](../briefs/agent-pools.md), [plan](../plans/agent-pools.md),
[ADR](../adr/181-agent-pools.md), pool and both test files, plus the
[offline trial](../plans/pool-site.md).

## Findings

**[BLOCKER] P1 — partial executor startup permits claims.** Open at
`maple/durable/pool.py:77`. The first submitted thread may call
`run_once` before the second thread starts. A later thread creation failure
then withdraws registrations but cannot undo a claim or handler invocation.
Hold every poll behind a startup event until all submissions succeed.
On startup failure, set stop before releasing that event and joining.
Add a regression test for zero polls and complete withdrawal on failure.

## Evidence

`/tmp/maple-durable-1223/env/bin/python -B -m pytest -p no:cacheprovider -q tests/durable/test_pool.py` (excerpt)

```text
tests/durable/test_pool.py ......................                        [100%]
============================== 22 passed in 2.28s ==============================
```

Separate local probe with two slots and a mock worker. The first poll sets
an event. Patched `Thread.start` for `maple_1` waits up to 250 ms for
that event then raises RuntimeError. Recorded output follows.

```text
thread unavailable polled: True withdrawals: 2
```

## Scope and verdict

Return to G3 for P1. Registration rollback, in-flight drain, idle polling
and bounded IDs are covered. The live test uses a barrier to inspect
concurrent leases and checks process identities and queued work across
replacement. Live database execution and installed artifact checks remain
with G5. The site plan requires independent fencing and explicit approval
for promotion. No remote operations performed.

## Recheck at 158820b

**G4 pass. P1 blocker resolved.** Every submitted worker now waits for
all submissions. On failure, the supervisor sets stop before releasing
the waiting workers, so they exit without polling. The regression covers
the propagated failure, stop event, absent first poll and both withdrawals.

Repeated the original two-slot failure probe independently.

```text
thread unavailable polled: False withdrawals: 2
```

`/tmp/maple-durable-1223/env/bin/python -B -m pytest -p no:cacheprovider --no-cov -q tests/durable/test_pool.py` (excerpt)

```text
tests/durable/test_pool.py .......................                       [100%]

============================== 23 passed in 0.34s ==============================
```
