# MAPLE recovery qualification · 24 December 2026

**Lab verdict** · The candidate recovered committed work after storage and
network faults. It refused stale workers, restored synchronous replication
after a controlled promotion and rejected promotion on incomplete evidence.
The runtime and load harness match f29a873. Commit 76f0ba5 includes the
new test tools. No production controller was installed.

[Brief](../briefs/recovery-boundaries.md) · [Architecture](../adr/184-recovery-boundaries.md) ·
[Plan](../plans/recovery-boundaries.md) · [Code review](../reviews/recovery-boundaries.md) ·
[QA](recovery-boundaries-independent.md) · [Security](recovery-boundaries-security.md)

## Work log · Central time

| Window | What happened |
| --- | --- |
| 10:50–10:52 | Two-minute timed load using the private Mac database. Separate preflight on Linux identified both prior units as absent. KVM load 5.38. |
| 10:51:18–10:51:47 | Live three-host connection cut. One capped KVM job. Both units absent and inactive afterwards. Zero trial SSH clients and KVM load 6.34. |
| 10:52–10:58 | Full suite against a fresh PostgreSQL 17.12 server and loopback NATS. Independent live and negative checks in separate directories. Both regression services stopped. |
| 10:59:21 | First persistent guest failed during initdb. QEMU reported a thread creation failure under the existing resource caps. No receipt had been accepted. |
| 10:59:27 | A new image using native asynchronous I/O passed under the same caps. Rebooted the same disk with a new guest process. Verified shutdown and both scopes absent. |
| 11:00 | Matched all six files against their pre-suite SHA-256 hashes. Audited the timed ledger separately. |

## Three-host interruption during completion

The Mac relayed only the temporary cloud worker's encrypted connection.
The local Linux PostgreSQL database remained reachable to the observer
and replacement. The worker executed finish_task inside a transaction.
Before allowing its commit, the observer verified the lease was still
visible, severed the relay and denied reconnection. The cloud worker
received no acknowledgement. After the eight-second lease expired, the
replacement held the same task. On reconnection the old generation
could neither renew nor complete. The original key returned the same
run, with one completion and the replacement's result.

Actual output, excluding systemd invocation identifiers

```text
primary maple-three-trl24.scope postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
standby maple-trial-qhwmdbup.service postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
preflight_passed 2.3.0.dev0+gf29a873
{'held': 'confirmed'}
uncommitted cloud completion invisible on primary
{'commit_error': 'DATABASE_ERROR'}
{'offline': 'DATABASE_UNAVAILABLE'}
{'launched': 'replacement'}
{'held': 'confirmed', 'agent': 'replacement'}
original task reclaimed [('remote-1', 1), ('replacement-1', 2)]
{'rejected': 'renew_task', 'reason': 'STALE_LEASE'}
{'rejected': 'finish_task', 'reason': 'STALE_LEASE'}
{'clean': True, 'cpu_usec': 6561964, 'peak': 110317568, 'oom': 0, 'load': 5.255859375}
one completion, original receipt and task verified
{'drained': 'replacement'}
{'expired_identities': [['remote-1', 'cloud', True], ['replacement-1', 'runner', True]]}
{'counts': [1, 1, 1, 0], 'failed_login_confirmed': True}
{'stopped': True}
{'clean': True, 'cpu_usec': 2214403, 'peak': 242352128, 'oom': 0, 'load': 0.2744140625}
trial complete 28.53
```

The first resource row is the cloud KVM, the second is aroora. The
[existing trial caps](../plans/three-host-pools.md) applied. PostgreSQL
18.7 on Linux, Python 3.14. No public port, firewall change or production
service probe. This isolates one link and leaves the primary up.

## Abrupt loss of a disk-backed VM

On aroora, a fresh QEMU guest with no network interface used a 256 MiB
sparse ext4 image under a private MAPLE directory on host NVMe. The
delegated user scope limited QEMU and its launcher to one CPU, 64 tasks,
768 MiB with swap disabled and a 135-second deadline. The driver ran the
candidate SQL directly inside the guest using synthetic owner credentials
and no application network. It confirmed fsync, full page writes and
synchronous commit, recorded the committed receipt and task outside the
guest, then issued a second submission inside an open transaction.
Only the controller's QEMU child was killed. There was no standby or
promotion. A fresh guest booted from the same raw disk, retried the
original key, compared both IDs and checked database row counts.

```text
first qemu exit -9 disk mounted True
restart qemu exit 0 disk mounted True
WAL redo, original run and task unchanged, 1 run 1 task 2 events, open submission absent, disk unmounted
first.log:RECEIPT 2b69e512-9828-43dd-97d1-7cf1f3cec3b8
first.log:TASK c70fbdb1-5163-4bae-beec-5f069fe387b1
first.log:UNCOMMITTED 1626d9d0-24b2-486a-9dfa-2b839d0a19d9
restart.log:RECEIPT 2b69e512-9828-43dd-97d1-7cf1f3cec3b8
restart.log:TASK c70fbdb1-5163-4bae-beec-5f069fe387b1
```

PostgreSQL reported redo done at `0/1834348`. The guest stopped cleanly
after recovery. The recovered disk SHA-256 was
`5ca2f7151a9a3a005cd71c39a7b09b8368c09752ade1583d7faec71ca2a258b2`.
Retained directories under the MAPLE operator's home are
`maple-power-38a7s4vt` (failed, 42 MiB) and `maple-power-hyx7pq1r`
(passed, 57 MiB). Host power and controller caches survived. This is
guest power-loss evidence only.

## Repeatable Mac drills

Use a trusted toolchain with the durable extra, PostgreSQL 17 binaries
on PATH and free scratch space. Each command creates private data under
/tmp and leaves the stopped cluster for inspection. The APFS probe needs
macOS. No external DSN is accepted. The controller alone stops its
disposable writer and creates a new peer from a stopped copy. Downtime
includes cold copying. Neither the observed times nor a controlled stop
establish production election or a recovery SLA.

```text
$ python -m tools.durable_disk_crash_drill
private crash lab retained at /tmp/maple-crash-z_v1__xc
APFS device /dev/disk3s5
immediate shutdown with open submission, same-directory WAL redo confirmed
2/2 receipts and results, unfinished submission absent, server stopped
$ python -m tools.durable_wire_cut_drill
private wire lab retained at /tmp/maple-wire-_zn4xwic
pre-commit cut: DATABASE_ERROR, no runs, tasks or events
lost COMMIT reply: DATABASE_ERROR, original receipt recovered
same key: unchanged history, conflict refused, one verified result
server stopped
$ python -m tools.durable_reseed_drill
private reseed lab retained at /tmp/maple-reseed-7sbq1ou1
primary fenced, receipt reconciled, promoted through _Watermark(cluster=7722914532861532740, timeline=1, position=22816688)
synchronous peer restored after 0.833s on _Watermark(cluster=7722914532861532740, timeline=2, position=22817072)
2/2 receipts and results on replacement, all servers stopped
$ python -m tools.durable_partition_drill
private drill retained at /tmp/maple-partition-r_t7gahb
reconnected renew_task refused: STALE_LEASE
reconnected finish_task refused: STALE_LEASE
takeover through completion: 3.092s
first worker renewal failed: DATABASE_UNAVAILABLE
lease history: [('one', 1), ('two', 2)]
2 keyed calls, 1 provider update, 1 recovered result
server stopped
$ python -m tools.durable_commit_loss_drill
private commit lab retained at /tmp/maple-commit-r4630mc2
sender connection overrides error-only role messages
new submission: COMMIT_UNCONFIRMED, one local row
offline replay: COMMIT_UNCONFIRMED, history unchanged
online replay: original receipt and history on both servers
one eligible task, one verified result
both servers stopped
```

A separate pause after confirmed replay produced

```text
promotion blocked: ('REPLAY_UNCONFIRMED',)
still in recovery: True
```

Independent QA also supplied an incorrect cluster ID and observed that
the standby remained in recovery. See the linked QA report.

## Regression and short load

```text
3150 passed, 7 skipped, 5 subtests passed in 315.60s (0:05:15)
46 passed in 0.73s
Success: no issues found in 6 source files
No broken requirements found.
No known vulnerabilities found
```

The 46 focused checks overlap the suite. The seven skips cover two NATS
driver-absence cases, two inapplicable policy cases and three missing
protobuf cases. An existing async fixture scope warning remains. Black,
isort, Flake8 and mypy checked the six new files. The security reviewer's
offline environment lacked pip-audit. The separate integrated environment
ran `python -m pip_audit --local --skip-editable` and excluded the editable
MAPLE checkout. The audit covers installed distributions only.

Two additional environments exercised five skipped branches. The Python
3.8 environment lacked the NATS driver. The Python 3.12 environment
used only the pure Python sources from the verified 7.37.1 protobuf
wheel. The two transport policy skips remain inapplicable. Counts overlap.

```text
$ python -m pytest -q -o addopts= tests/broker/test_broker_config_fidelity.py --tb=short
22 passed, 1 warning in 0.39s
$ python -m pytest -q -o addopts= tests/core/test_serialization.py --tb=short
29 passed in 0.06s
```

The Mac admitted 3,000 of 3,000 scheduled calls over 120.005 seconds,
eight workers, 25/s and a 50 ms step. No misses. Total 120.215 seconds.
Receipt p95 was 5.295 ms and ready-to-start p99 was 46.208 ms.
The separate [ledger audit](durable-load-audit.md) adjusted the count
and ranks for 3,000 calls and returned

```text
integrity_check
ok
rows|keys|runs|bad_ids|bad_times|receipts_under_target|starts_under_target
3000|3000|3000|0|0|3000|3000
rank|ms
1500|3.8470839790534228
2850|5.2945420029573143
2970|6.603208021260798
rank|ms
1500|13.904
2850|40.733
2970|46.208
```

## Production gates

Keep dispatch closed on missing or contradictory evidence. Before a
physical test, dedicate a host and storage device to disposable MAPLE
data. Keep the receipt ledger and power-control log outside that failure
domain. Have a separate authorized administrator verify asset identity,
restart inhibition and storage write exclusion through the infrastructure
control plane. Record times, power state, device identifiers and readback.
A separate SSH session under the same account cannot provide this guarantee.

Separate a storage survival test from a promotion test. For storage
survival, keep all replicas read-only, restore power to the sole lab
writer, require WAL redo and match every acknowledged receipt and result
against the ledger. Check uncommitted work is absent. For promotion,
keep the old writer fenced and follow the [standby checks](../durable-readiness.md)
and the incident lead's decision. Restore a synchronous peer on a new
volume before normal dispatch. Do not restart a former writer. Production
automatic failover and a day-long steady load remain separate gates.
