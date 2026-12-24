# Independent G5 QA · 2026-12-24

**Pass for the three local drills.** Python 3.12.16, PostgreSQL 17.12,
macOS, working tree at bdd0b5bc20ea50cc815ce90dfaf20df6253a3cff.
Git blob prefixes identify the candidate files before and after execution.

| Drill | Tool | Test |
| --- | --- | --- |
| wire_cut | 4fca64018613 | 935a1a92a58c |
| disk_crash | b65d010c4fb0 | a08f977aba79 |
| reseed | 978ee3a0fec2 | 6d5fd78f21bb |

## Regression and live execution

The default run skipped the opt-in wire test. Enabling it exercised all
three test files, including malformed frames, missing redo, incomplete
shutdown, replay lag, wrong ancestry and empty ledger. Both runs emitted
a pytest-asyncio deprecation warning about fixture loop scope.

```text
$ python -m pytest -p no:cacheprovider -q tests/durable/test_{wire_cut,disk_crash,reseed}_drill.py
======================== 45 passed, 1 skipped in 2.17s =========================
$ MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -p no:cacheprovider -o addopts='' -q tests/durable/test_{wire_cut,disk_crash,reseed}_drill.py
46 passed in 0.75s
$ python -m tools.durable_wire_cut_drill
private wire lab retained at /tmp/maple-wire-qt8bky37
pre-commit cut: DATABASE_ERROR, no runs, tasks or events
lost COMMIT reply: DATABASE_ERROR, original receipt recovered
same key: unchanged history, conflict refused, one verified result
server stopped
$ python -m tools.durable_disk_crash_drill
private crash lab retained at /tmp/maple-crash-pv10hfdc
APFS device /dev/disk3s5
immediate shutdown with open submission, same-directory WAL redo confirmed
2/2 receipts and results, unfinished submission absent, server stopped
$ rg 'redo starts|redo done|automatic recovery' /tmp/maple-crash-pv10hfdc/server.log
2026-12-24 10:53:30.855 CST [85427] LOG:  database system was not properly shut down; automatic recovery in progress
2026-12-24 10:53:30.855 CST [85427] LOG:  redo starts at 0/151B660
2026-12-24 10:53:30.857 CST [85427] LOG:  redo done at 0/15C2718 system usage: CPU: user: 0.00 s, system: 0.00 s, elapsed: 0.00 s
$ python -m tools.durable_reseed_drill
private reseed lab retained at /tmp/maple-reseed-w_nl7vzl
primary fenced, receipt reconciled, promoted through _Watermark(cluster=7722914746323262921, timeline=1, position=22816688)
synchronous peer restored after 0.914s on _Watermark(cluster=7722914746323262921, timeline=2, position=22817072)
2/2 receipts and results on replacement, all servers stopped
```

## Independent negative trial

Seeded another disposable synchronous pair and submitted the first receipt.
Passed `replace(target, cluster=target.cluster+1)` to `_failover` with the
real receipt and unchanged timeline and position. After refusal, checked
the primary PID file and queried `SELECT pg_is_in_recovery()` on the peer.
The standby stayed in recovery. Checked both PID files after context exit.

```text
/tmp/maple-qa-8najhjyo
wrong cluster or timeline
primary PID present False
standby in recovery True
postmasters remaining []
```

No defects observed in these runs. Scope ends at single-host database
crash, Unix socket interruption and controlled failover. Physical power
loss requires a separate target and independent control. Timed soak,
repository-wide regression and security sign-off are separate checks.
