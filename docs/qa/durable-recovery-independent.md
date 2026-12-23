# Independent local recovery verification

**QA Engineer · 2026-12-23 · G5 subset passed**
Runtime and helpers at `3997834` with two working-tree drills. Git blob IDs were unchanged across both trials.

| Drill | Git blob |
| --- | --- |
| Replication | `7e85f790f536ebcd99671aba0b9fb925f9b1e558` |
| Partition | `8b9abcc3526d5314676c4242229401b47a744714` |

## Evidence against the [brief](../briefs/durable-runtime.md)

| Criterion | Fault and observed result |
| --- | --- |
| A2 · ownership | During a three-second lease, the first worker lost its dedicated socket. Generation 2 took over. On reconnection the former owner could neither renew nor complete. Promotion also rejected the old generation’s completion. |
| A3 · keyed effect | The first handler waited after the SQLite service committed. The replacement retried with the same key. Each trial recorded two calls, one update and one result. |
| A5 · database disruption | With synchronous streaming, fsync, full-page writes and synchronous commit enabled, immediate primary shutdown preceded manual promotion. Admission failed on the standby before promotion and on the stopped primary. Completed, leased and queued receipts reconciled against the independent JSON ledger before dispatch resumed. All three results matched. |

One Darwin arm64 machine, 12 logical CPUs, 16 GiB RAM, Python 3.12.16, pg8000 1.31.8 and PostgreSQL 17.12. Each invocation created a fresh private Unix-socket lab. Both worker instances in the partition test shared one Python process. No failures observed. The retained labs had no postmaster PID files after execution.

## Reproduction and output

With the local environment activated and PostgreSQL binaries on PATH, the loop exited 0.

```sh
for i in 1 2; do
  python -m tools.durable_replication_drill && python -m tools.durable_partition_drill || exit 1
done
```

```text
private replication lab retained at /tmp/maple-replica-48bxrxva
synchronous streaming confirmed, standby refused admission
former primary refused admission: UNSAFE_SOCKET
3/3 receipts reconciled after 0.270s
3/3 results, stale write refused after 3.087s
both servers stopped
private drill retained at /tmp/maple-partition-kw_b9gz5
reconnected renew_task refused: STALE_LEASE
reconnected finish_task refused: STALE_LEASE
takeover through completion: 3.063s
first worker renewal failed: DATABASE_UNAVAILABLE
lease history: [('one', 1), ('two', 2)]
2 keyed calls, 1 provider update, 1 recovered result
server stopped
private replication lab retained at /tmp/maple-replica-7q3qts2r
synchronous streaming confirmed, standby refused admission
former primary refused admission: UNSAFE_SOCKET
3/3 receipts reconciled after 0.288s
3/3 results, stale write refused after 3.149s
both servers stopped
private drill retained at /tmp/maple-partition-kd328wgq
reconnected renew_task refused: STALE_LEASE
reconnected finish_task refused: STALE_LEASE
takeover through completion: 3.092s
first worker renewal failed: DATABASE_UNAVAILABLE
lease history: [('one', 1), ('two', 2)]
2 keyed calls, 1 provider update, 1 recovered result
server stopped
```

The [release criteria](../plans/durable-runtime.md) still require separate evidence for independent hosts, 2 and 8 worker processes, 15-second leases and p99 recovery over at least 100 trials. These checks cover only the scenarios above. Full regression and security sign-off are separate.
