# Durable runtime code review

2026-12-23 · Code Reviewer · G4 · feat/durable-runtime

Reviewed the integrated working tree on 4a71c85 against the [brief](../briefs/durable-runtime.md), [contract](../plans/durable-contract.md), [plan](../plans/durable-runtime.md) and [ADR 172](../adr/172-durable-execution-authority.md). Scope covers maple/durable, CLI routing, package metadata, the PostgreSQL workflow and lock, tests, the ticket example and the load harness.

## Findings

| Severity | Location at first review | Finding and required change | Status |
| --- | --- | --- | --- |
| Major | worker.py, _attempt | A delayed claim response can start an opaque handler after a replacement worker has already recorded uncertainty. Check freshness before dispatch. Keep provider-side protection for pauses after dispatch. | Fixed. Deadline and synchronous lease validation before invocation. |
| Major | schema.sql, claim_task and finish_task | When a pure branch fails on attempt three, its siblings stay leased or ready indefinitely on the terminal run. Cancel unfinished siblings in the same transaction on both exhaustion paths. | Fixed. Both paths cancel outstanding siblings. |
| Major | schema.sql, submit_run | Input and plan sizes are bounded but active queue depth is unrestricted. Enforce an atomic admission limit and reject overload explicitly while allowing existing receipts to replay. | Fixed. Serialized per workspace, with capacity and replay regression coverage. |
| Major | db.py, _transaction | A socket failure on close escapes as a driver exception that the CLI does not handle. Translate errors around the entire connection lifecycle. | Fixed. Connection close is inside the error boundary. |
| Major | schema.sql, decide_run and read_run | Resolution appears after the success or next stage it authorized. Record it before advancing. Include stage, action and attempt information when reading historical claims so operators can identify past work after stage changes. | Fixed. Ordered events include stage, action, generation and agent. |
| Major | worker.py, _Handler | The module-level dict subscription is evaluated on import on Python 3.8. The existing base CI matrix collects tests that import this module. Use a compatible typing alias. Static finding, no local 3.8 run. | Fixed by inspection. The alias now uses typing.Dict. |
| Minor | .github/workflows/security.yml | The security job installs dev and security extras. Include the durable dependencies in the automated audit. | Fixed by inspection. The security job includes the durable extra. |

## Evidence

Used Python 3.12.16 and the private local PostgreSQL cluster with a separate database named durable_g4. Pytest also warned about the unset asyncio fixture loop scope.

```text
$ python -m pytest tests/durable tests/test_durable_workflow.py -o addopts= -q
........................................................................ [ 67%]
...................................                                      [100%]
107 passed in 5.95s
```

For each exhaustion path, lease branches a and b from a three-way pure group. Complete a with errors three times or expire its lease three times, moving the fixture timestamps to simulate elapsed time. Inspect the run after recovery. Separately resolve an opaque handler error and read the event kinds in revision order.

```text
failure failed [('a', 'failed'), ('b', 'leased'), ('c', 'ready')]
expiry failed [('a', 'failed'), ('b', 'leased'), ('c', 'ready')]
resolve ['accepted', 'queued', 'claimed', 'uncertain', 'succeeded', 'resolve']
```

Hold back the first worker's claim reply, advance the task lease to expiry in the fixture, and have another worker process the expired opaque claim before returning the first response.

```text
before first dispatch needs_reconciliation
finish STALE_LEASE
provider calls ['called']
```

Shut down the client socket between two SELECT 1 operations on the same connection. Print the exception type and its context.

```text
<class 'pg8000.exceptions.InterfaceError'> <class 'BrokenPipeError'>
```

## Integrated recheck

Rechecked the working tree including the statistics changes and the same local database populated by the first review. The suite includes eight simultaneous submissions for one available place, duplicate replay at capacity, conflicting replay and readmission after cancellation. Both SQL files are covered by the package data glob. The security workflow and Python 3.8 alias were checked by inspection. This session did not run hosted CI or Python 3.8.

```text
$ python -m pytest tests/durable tests/test_durable_workflow.py -o addopts= -q
........................................................................ [ 56%]
.......................................................                  [100%]
127 passed in 9.19s
```

The same independent probes now produce the following output, including gauges after the failure and recovery transitions.

```text
failure failed [('a', 'failed'), ('b', 'cancelled'), ('c', 'cancelled')]
retry_exhausted 1
expiry failed [('a', 'failed'), ('b', 'cancelled'), ('c', 'cancelled')]
retry_exhausted 1
resolve ['accepted', 'queued', 'claimed', 'uncertain', 'resolve', 'succeeded']
before first dispatch needs_reconciliation
dispatch STALE_LEASE
provider calls []
unresolved_effects 1
<class 'maple.durable.db.DurableError'> DATABASE_ERROR
```

Statistics tests cover operator access, cross-workspace refusal, queue eligibility, delayed work, approval age, lease expiry and all three effect policies. Retry exhaustion is a gauge of failed runs plus unresolved exhausted keyed attempts. It may decrease after reconciliation. A successful lease check cannot protect a provider from a process pause after dispatch. Provider idempotency or explicit reconciliation remains necessary.

## Scope and verdict

The pilot uses explicit schema installation, scoped registrations, pinned action policies, a separate optional driver and an independent SQLite service fixture. The load harness uses threads and a synthetic lost-reply scenario. Independent process failover, restore, release documentation, changelog, hardware coverage and the 24-hour soak require separate release evidence.

**G4 pass for the local synthetic runtime.** All seven findings are closed. Release approval remains separate.
