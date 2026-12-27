# G4 review of Phase 21 distributed scheduling

Code Reviewer · 2026-12-27 · `eb82941..3136005` · [Brief](../briefs/studio-scheduler.md) · [Plan](../plans/studio-scheduler.md)

## Verdict

**Pass G4 at `3136005`.** The initial review returned `d4790d0` to G3. The MAJOR below is resolved. No open BLOCKER or MAJOR findings.

| Severity | Location | Finding | Required change |
| --- | --- | --- | --- |
| MAJOR | `tools/studio_scheduler.py:122–129`, `tools/_studio_pg_scheduler.py:74–77` | The batch binds policy and jobs only. After a controller loss, omitting `--workers` selects the local executor for the same logical host names. The standby can record completion without contacting the intended replacement host. | Bind the execution mode and approved host mapping to the batch before dispatch. Reject missing or changed remote configuration on recovery. Add a regression test proving refusal leaves the reservation intact. |

## Initial evidence at `d4790d0`

In a disposable Unix-socket PostgreSQL cluster I used a one-job, two-host policy, two attempts and a synthetic executor that raised on the first dispatch. I expired the lease in the fixture and supplied the identical batch to `python -m tools.studio_scheduler standby --tenant demo --workspace lab` without a roster. No external host was contacted. The synthetic executor exercised the same reservation path as a pinned executor.

```text
simulated crash on east
{"done": 1, "failed": 0, "quarantined": 1, "queued": 0, "revision": 3, "running": 0}
```

Targeted test output follows. The first invocation lacked the PostgreSQL fixture opt-in. I then ran those 11 cases in the disposable cluster with `MAPLE_TEST_POSTGRES=1`.

```text
$ python -m pytest -q tests/test_studio_{channel,workers,control}.py tests/durable/test_{pg_scheduler,scheduler_runtime}.py
======================== 44 passed, 11 skipped in 5.45s ========================
$ python -m pytest -o addopts= -q tests/durable/test_pg_scheduler.py tests/durable/test_scheduler_runtime.py
...........                                                              [100%]
11 passed in 1.14s
```

## Recheck at `3136005`

The first lease now records the execution mode under the row lock. SSH mode includes a digest of the canonical roster and per-host keys. Controller operations check that binding. Studio retains access to counts and decisions. The new regression test exercises omitted workers, changed port and changed pin, checks for zero process launches and verifies that the original binding can acquire the next epoch.

I repeated the same crash and lease expiry probe on a fresh private cluster. The CLI refused to recover an embedded reservation locally. The snapshot and revision remained identical. All targeted cases ran with the database fixture enabled.

```text
$ python -m pytest -o addopts= -q tests/durable/test_pg_scheduler.py tests/durable/test_scheduler_runtime.py tests/test_studio_workers.py tests/test_studio_channel.py tests/test_studio_control.py
........................................................                 [100%]
56 passed in 3.22s
simulated crash on east
Check the batch, scope, database and current lease before retrying.
exit 2 unchanged True {'version': 0, 'paused': False, 'pending': None, 'revision': 1, 'quarantined': 0, 'queued': 0, 'running': 1, 'done': 0, 'failed': 0}
```

The trusted operator must keep the private worker directory unchanged throughout the run. OpenSSH reads the pin file on each lazy process launch.

## Scope

Reviewed row locking, lease and revision checks, expiry, pause settlement, reply framing, process ownership, managed command routing, browser controls and the replication drill. The diff leaves the public SDK and core schema unchanged. Operator documentation and changelog are outside this range. Browser, full regression, physical host and replication execution are outside this review.
