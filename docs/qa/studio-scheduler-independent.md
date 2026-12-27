# Independent scheduler QA · G5 · 3136005

QA Engineer, 2026-12-27. Tested eb82941..3136005 with Python 3.12.16 and PostgreSQL 17.12 on private Unix sockets. **Component verdict PASS** with a resume caveat. Browser, physical site, release documentation, full regression and security sign-off are separate checks.

## Acceptance checks

| Brief | Evidence | Result |
|---|---|---|
| 1 | Two ledger clients raced at a barrier. Exactly one won. Tests rejected expired, wrong-owner, stale revision and epoch launches, clock rollback and corrupted snapshots. The replication drill below recovered a running wave after fencing the old writer. | Pass |
| 2 | Local pipe workers rejected wrong hosts, duplicate fields, boolean and oversized values, bad nonces, truncated frames, wrong results and replay. Partial reads and lock contention timed out. The replica drill executed a DurableWorker step once. SSH roster tests ran locally. | Pass for local execution |
| 3 | Forced one process to exit on its first request. The second process finished the batch within two attempts per job. | Pass |
| 4 | Managed control, transaction and runtime tests verified counts only, separate author/reviewer, stale and expired requests, replay, rejection, pause before admission and pause between waves. | Backend pass |
| 5 | Local orchestration CLI, standby, takeover and worker loss tests passed. No public SDK files in the diff. | Local regression pass |

## Execution evidence

Ran `bash /tmp/maple21qa/target` with isolated PostgreSQL and `python -m pytest -q -o addopts= tests/test_studio_workers.py`. The target ran pytest on tests/durable/test_{pg_scheduler,scheduler_runtime,studio_pool_step}.py and tests/test_studio_{control,orchestration,channel}.py with addopts cleared. Both emitted a pytest-asyncio deprecation warning about unset asyncio_default_fixture_loop_scope.

```text
56 passed in 4.10s
9 passed in 0.04s
```

Ran `python -m tools.studio_scheduler_drill` against its own fresh disposable pair.

```text
Synchronous standby replayed the schedule and workflow receipt
Old writer offline, old controller fenced, receipt preserved
{'done': 3, 'failed': 0, 'queued': 0, 'running': 0, 'revision': 5, 'quarantined': 1}
```

Independent probe used run_agents with two single-slot square hosts, quota one, attempts two and values 0, 998 and 999. Each host had its own Channel. East read one line and exited with code 3. West ran SCRIPT. Printed report, calls and persisted attempt counters.

```text
{'revision': 5, 'quarantined': 1, 'queued': 0, 'running': 0, 'done': 3, 'failed': 0}
[('east', 0, False), ('west', 0, True), ('west', 998, True), ('west', 999, True)]
[2, 1, 1]
```

## Execution binding recheck

At 3136005, test_recovery_requires_same_worker_binding rejected CLI takeover with no workers, a changed port or a changed host key. All three attempts left the reservation intact and launched no process. The original binding acquired the next epoch.

An independent PostgreSQL probe reserved a running wave with a synthetic SSH binding. A separate Studio controller successfully paused admission and read counts. Embedded, local and different SSH controllers each tried read, acquire, authorize and write using the correct lease details. All twelve returned the execution mismatch error. Reading through the original binding still returned revision one and the original wave.

```text
{'version': 2, 'paused': True, 'pending': None, 'revision': 1, 'quarantined': 0, 'queued': 2, 'running': 1, 'done': 0, 'failed': 0}
12 mismatched operations refused, original wave preserved
```

## Operator finding at d4790d0

Approve pause, run three jobs, then approve resume. An immediate new controller encounters the prior 60-second lease. Standby sees no running reservation and returns the existing queue.

```text
<class 'tools._studio_leases.Busy'> Ledger busy
{'revision': 1, 'quarantined': 0, 'queued': 3, 'running': 0, 'done': 0, 'failed': 0}
```

Resume restores permission to dispatch. Operators should wait for lease expiry and use `run` to restart queued work. In a separate disposable database I simulated expiry after the same pause and resume and confirmed the normal run completed.

```text
{'revision': 5, 'quarantined': 0, 'queued': 0, 'running': 0, 'done': 3, 'failed': 0}
```
