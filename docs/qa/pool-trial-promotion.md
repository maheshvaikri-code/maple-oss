# Pool trial T1 · Local promotion · 2026-12-23

**QA verdict — pass for T1.** Two consecutive runs exited 0 with fresh
PostgreSQL pairs on one Mac. Each run preserved one queued receipt across
promotion and produced one completion. The frozen wheel at f29a873 had
SHA-256 `fa49183756cbbf4a3d2c6131424ca22841bd86886874b4d2fa89f2d42ff9e1d7`.

The external probe adapted the kit's `tests/durable/test_site_handoff.py`.
It checked synchronous streaming, durability settings, private Unix sockets
and matching system identifiers before stopping the original writer with
`pg_ctl -m fast`. It confirmed the PID file was gone and the original socket
unusable. The probe required an empty blocker list from `promotion_report`
for the saved run ID and flush watermark before issuing a separate promotion
command. Missing fence confirmation, missing, empty or incorrect ledgers,
and duplicate IDs all failed that gate.

Before dispatch the probe checked recovery had ended, transactions were
writable, the original queued status was unchanged and discovery was empty.
It called the installed `run_pool` as runner with one slot. The handler
checked the effect key and live registration and requested drain. Separate
sender processes checked the original payload, worker identity, marker and
result before and after replay. The probe checked withdrawal and counted
runs, tasks and completion events.

The stop established only local process isolation. Independent fencing
remains mandatory for any multi-host promotion. This exercise covered a
controlled shutdown and synthetic pure echo. It cannot establish crash
survival, host isolation, throughput or exactly-once external effects.
No remote resources, application edits or full regression run were part
of T1. The probe and environment paths are temporary on the trial Mac.

## Local command and second execution

```sh
set -e
shasum -a 256 /tmp/pool-t1.uyDrHOlE/probe.py
cd /tmp/maple-pool-58a7d66/confirm.4FcjoDZS/verification
export PYTHONPATH="$PWD" PATH="/tmp/maple-durable-1223/pg/bin:$PATH"
../env/bin/python -u /tmp/pool-t1.uyDrHOlE/probe.py
```

```text
1c95f7cc76711ee157d5bca1de016a8bf8bb100689ce4f4a3a238490ac6c312b  /tmp/pool-t1.uyDrHOlE/probe.py
2.3.0.dev0+gf29a873 /private/tmp/maple-pool-58a7d66/confirm.4FcjoDZS/env/lib/python3.12/site-packages/maple/durable/pool.py
17.12 sync streaming, Unix only, same system ID
queued {'run_id': 'e0279800-e6a2-4d85-8d64-3bab4beba254', 'task_id': '8cb2413f-79fc-4311-8d10-7698641bae87'}
verify NOT_COMPLETE
flush 0/15E1788
verify UNSAFE_SOCKET
fenced False ledger ('e0279800-e6a2-4d85-8d64-3bab4beba254',) PromotionReport(replay_lsn='0/15E1800', received_lsn='0/15E1800', receipts=1, blockers=('FENCE_UNCONFIRMED',))
fenced True ledger None PromotionReport(replay_lsn='0/15E1800', received_lsn='0/15E1800', receipts=1, blockers=('LEDGER_MISSING',))
fenced True ledger () PromotionReport(replay_lsn='0/15E1800', received_lsn='0/15E1800', receipts=1, blockers=('LEDGER_MISMATCH',))
fenced True ledger ('cd05d59e-e7fe-44b7-ad9c-53d5bd00c1f0',) PromotionReport(replay_lsn='0/15E1800', received_lsn='0/15E1800', receipts=1, blockers=('LEDGER_MISMATCH',))
duplicate INVALID_LEDGER
fenced True ledger ('e0279800-e6a2-4d85-8d64-3bab4beba254',) PromotionReport(replay_lsn='0/15E1800', received_lsn='0/15E1800', receipts=1, blockers=())
writable, unchanged queued status, empty registry
active ['node_a-1']
dispatch ['8cb2413f-79fc-4311-8d10-7698641bae87'] registry after drain []
verify {'run_id': 'e0279800-e6a2-4d85-8d64-3bab4beba254', 'task_id': '8cb2413f-79fc-4311-8d10-7698641bae87'}
replay {'run_id': 'e0279800-e6a2-4d85-8d64-3bab4beba254', 'task_id': '8cb2413f-79fc-4311-8d10-7698641bae87'}
verify {'run_id': 'e0279800-e6a2-4d85-8d64-3bab4beba254', 'task_id': '8cb2413f-79fc-4311-8d10-7698641bae87'}
runs, tasks [1, 1] completions 1
both stopped, temporary cluster directory removed
```
