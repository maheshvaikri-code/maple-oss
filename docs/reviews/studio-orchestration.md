# G4 review of Studio orchestration at 4f84988

Code Reviewer · 2026-12-27 · dbadecc..4f84988 · [Brief](../briefs/studio-orchestration.md) · [Plan](../plans/studio-orchestration.md)

## Findings

| # | Severity | Location | Finding | Suggested fix | Resolution |
|---|---|---|---|---|---|
| 1 | BLOCKER | tools/studio_orchestration.py:71–74 | A stale controller can launch new work on a quarantined host after takeover. The pool queues the entire wave and checks leadership only after every callback returns. AC3 requires fencing prior leaders. | Check live owner, epoch and revision as each worker admits a task, before calling the executor. Abort on mismatch. Test queued callbacks across takeover. | Fixed and verified at 4f84988 |

## Initial evidence at effc928

Ran `python -m pytest -q tests/test_studio_{orchestration,leases,slot,placement}.py | tail -8` with the supplied environment. Final line of stdout follows.

```text
============================== 91 passed in 4.41s ==============================
```

A separate local Python probe used a temporary ledger, three eight-slot square hosts, one tenant with quota 17, one attempt, and jobs with values 0 through 16. A barrier held the first 16 callbacks. One advanced the ledger clock by 61 seconds and ran a second supervisor on the same batch before releasing the others via an event. The seventeenth callback printed its value and the event state. The original supervisor raised only after this extra dispatch.

```text
successor {'revision': 2, 'quarantined': 3, 'queued': 0, 'running': 0, 'done': 0, 'failed': 17}
new dispatch after takeover 16 True
Ledger busy
```

The existing takeover test covers completion of an already active child. Here the successor had finished reconciliation before the previous controller invoked a fresh executor.

## Recheck at 4f84988

The original verdict returned the change to G3. Repeating the barrier and event probe with a callback list produced the following output.

```text
successor {'revision': 2, 'quarantined': 3, 'queued': 0, 'running': 0, 'done': 0, 'failed': 17}
Expired lease, stale epoch or stale revision
executor calls [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
```

The queued task never reached the executor. Each thread now checks owner, expiry, epoch and revision under the ledger lock before admission. The regression test holds all sixteen threads until takeover and checks the exact callback set. Reviewed standby polling, bounded waits, completed-batch handling and rejection of unrelated nonempty SQLite files. Already admitted tasks can finish after takeover as documented.

Ran `python -m pytest -q --no-cov tests/test_studio_{orchestration,leases,slot,placement}.py | tail -3`. Final line of stdout follows.

```text
============================== 95 passed in 0.67s ==============================
```

## Scope and verdict

The diff stays within the planned private tools, tests and documentation. Reviewed placement, admission, recovery, SQLite serialization, worker protocol, documentation and changelog. PostgreSQL integration and the separate physical harness were outside this local test run.

**G4 pass.** No open findings.
