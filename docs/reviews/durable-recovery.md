# G4 review of local durable recovery

**Code Reviewer · 2026-12-23 · Pass**

Reviewed the working tree against `3997834` for [A2, A3 and A5](../briefs/durable-runtime.md) in [plan stages 4 and 5](../plans/durable-runtime.md). Scope covers the two new drill modules, `.github/workflows/durable.yml` and `tests/test_durable_workflow.py`.

## Findings

No open findings for this slice. The replication drill checks the synchronous peer, stops the old primary before promotion, reconciles the external receipt ledger before dispatch, then tests the stale generation and each final result. The partition drill establishes that the original worker can renew, cuts only its socket, exercises its real heartbeat failure and tests both stale operations while its replacement owns the task. The SQLite ledger counts deliveries and updates independently. Both commands run under the time-limited PostgreSQL job and fail the job on error.

Both drills use new private directories, leave the evidence on disk and stop their own servers. This is single-host evidence of manual promotion and two worker instances with a three-second initial lease. Independent-host failure and the plan's 15-second, multi-process percentile target require separate evidence.

## Local execution

Ran each drill twice on fresh PostgreSQL 17 clusters. The second run followed the workflow update adding both scenarios. Selected output follows. Pytest also warned about the unset asyncio default fixture loop scope.

```text
$ python -m pytest tests/test_durable_workflow.py -o addopts= -q
....                                                                     [100%]
4 passed in 0.31s
$ python -m tools.durable_replication_drill
private replication lab retained at /tmp/maple-replica-dmz6exr2
synchronous streaming confirmed, standby refused admission
former primary refused admission: UNSAFE_SOCKET
3/3 receipts reconciled after 0.290s
3/3 results, stale write refused after 3.108s
both servers stopped
$ python -m tools.durable_partition_drill
private drill retained at /tmp/maple-partition-wkyah047
reconnected renew_task refused: STALE_LEASE
reconnected finish_task refused: STALE_LEASE
takeover through completion: 3.053s
first worker renewal failed: DATABASE_UNAVAILABLE
lease history: [('one', 1), ('two', 2)]
2 keyed calls, 1 provider update, 1 recovered result
server stopped
$ python -m black --check tools/durable_{partition,replication}_drill.py tests/test_durable_workflow.py
All done! ✨ 🍰 ✨
3 files would be left unchanged.
$ python -m isort --check-only tools/durable_{partition,replication}_drill.py tests/test_durable_workflow.py
$ git diff --check 3997834
```

Ruff was unavailable in the review environment. Used the project's configured Black and isort checks. No hosted workflow was triggered.
