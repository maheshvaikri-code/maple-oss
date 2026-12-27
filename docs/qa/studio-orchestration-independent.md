# Phase 20 independent QA · dbadecc..4f84988

QA Engineer · Python 3.12.16 · local checkout · Class L · G5

**Local QA verdict — PASS for AC1–4.** No local defects reproduced. Overall G5 remains open for AC5, the separate DurableWorker and full regression results, and security review. This run used only logical hosts and disposable local ledgers. It establishes no physical host admission or rollout approval.

## Acceptance evidence

| AC | Exercise | Observed |
|---|---|---|
| 1 | Placement ceiling and isolation tests, documented three-job command, then both hosts drained in a new ledger | Three done at revision 3, then three queued at revision 1 with exit 1 |
| 2 | Lost, failed, duplicate and unexpected results, worker timeout and exhausted retries | Component assertions passed. Reopening an abandoned two-host wave quarantined both and preserved attempts 1, 1, 0 |
| 3 | Concurrent acquisition, lock expiry, stale revisions, rollback clock, takeover with late result, independent restart | Component assertions passed. Separate restart advanced revision exactly once |
| 4 | Isolated child, malformed replies, timeout cleanup, actual command and status subprocesses | Both commands exited 0 and agreed on all counts |
| 5 | Physical site rehearsal | Outside this local run. Require pinned channel, admission and cap evidence from the separate harness |

## Retest at 4f84988

The four additional regression tests exercised fencing of the 17th queued dispatch, takeover on expiry, the 65-wait cap and preservation of an unrelated SQLite file. Both component runs passed.

```text
pytest -q -o addopts= tests/test_studio_{placement,leases,slot,orchestration}.py
95 passed in 0.60s
95 passed in 0.56s
```

I also started separate CLI processes with the example batch and a real two-second initial lease. The first two standby probes rejected a missing ledger and a changed job value, respectively. The latter left revision 1 intact. With only east reserved and west drained, takeover quarantined east. A subsequent standby without drains left the stopped batch untouched. A fresh completed batch also stayed at its final revision. Each row shows flags, exit code, ledger existence and stdout.

```text
('--standby',) 2 False
('--standby',) 2 True
('--standby', '--drain', 'west') 1 True {"done": 0, "failed": 0, "quarantined": 1, "queued": 3, "revision": 2, "running": 0}
('--standby',) 1 True {"done": 0, "failed": 0, "quarantined": 1, "queued": 3, "revision": 2, "running": 0}
('--status',) 0 True {"done": 0, "failed": 0, "quarantined": 1, "queued": 3, "revision": 2, "running": 0}
() 0 True {"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 3, "running": 0}
('--standby',) 0 True {"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 3, "running": 0}
```

## Initial local regression at effc928

Ran twice with the requested interpreter environment. Pytest emitted a deprecation warning about the unset asyncio fixture loop scope.

```text
pytest -q -o addopts= tests/test_studio_{placement,leases,slot,orchestration}.py
91 passed in 0.53s
91 passed in 0.74s
```

Used the example in docs/studio-orchestration.md as stdin. Actual run, status and separate drained run output follows.

```text
{"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 3, "running": 0}
{"done": 3, "failed": 0, "quarantined": 0, "queued": 0, "revision": 3, "running": 0}
{"done": 0, "failed": 0, "quarantined": 0, "queued": 3, "revision": 1, "running": 0}
```

Wrote the example's first reserved wave to a fresh ledger, reopened it and called supervise with the lease clock advanced by 61 seconds. Actual return value follows.

```text
{'revision': 2, 'quarantined': 2, 'queued': 3, 'running': 0, 'done': 0, 'failed': 0}
```

## Independent boundary probes at effc928

Padded example JSON to 65,535 and 65,536 bytes. Both returned exit 0 with three done. At 65,537 bytes, UTF-16 encoding, 3,000 nested arrays and an extra top-level field each returned exit 2 without creating a ledger.

Varied one field at a time in initial(), asserting acceptance inside each interval and ValueError outside it. Output lists the values checked.

```text
slots [0, 1, 2, 7, 8, 9]
quotas [0, 1, 2, 31, 32, 33]
attempts [0, 1, 2, 3, 4]
hosts [0, 1, 2, 15, 16, 17]
tenants [0, 1, 2, 15, 16, 17]
jobs [0, 1, 255, 256, 257]
value [-1, 0, 1, 998, 999, 1000]
name [0, 1, 2, 23, 24, 25]
```
