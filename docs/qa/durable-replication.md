# Synchronous standby promotion · 2026-12-23

[ADR-172](../adr/172-durable-execution-authority.md) · [A5](../briefs/durable-runtime.md)
· [Executable drill](../../tools/durable_replication_drill.py)
· [Worker isolation](durable-partition.md)

## Reproduce

Use a non-root account, a checkout with the durable extra installed,
PostgreSQL 17 initdb, pg_ctl and postgres on PATH, and physical streaming
replication support. Run from the repository root.

```sh
python -m tools.durable_replication_drill
```

The drill ignores application connection settings. It creates two private
Unix-only clusters under a new /tmp directory. It stops both servers and
retains their data, log and JSON receipt ledger. Never restart the former
primary against live clients. Each run uses new storage.

## Acceptance procedure

1. Install the schema, provision separate sender, runner and replication
   logins, then cold-copy the stopped cluster before admitting work.
2. Require a streaming synchronous peer with a flush location and verify
   fsync, full page writes and synchronous commit. Check that a submission
   to the recovering standby fails.
3. Complete one echo task, claim another with a three-second lease, and
   leave a third queued. Record the three committed receipts outside
   PostgreSQL. All three runs occur after the initial copy.
4. Immediately shut down the test primary without a clean checkpoint.
   Require failed admission through its old socket before promoting the
   standby. Reconnect explicitly. No worker starts during reconciliation.
5. Compare every receipt, verify the original result and two pending states,
   and resubmit the queued key to check replay. Abort on any mismatch.
6. Start a replacement. During the reclaimed handler, try the original
   worker's completion using the old generation. Require STALE_LEASE.
   Verify the stable action ID, exactly two new dispatches, all three results
   and the original receipt set.

## Recorded evidence

Darwin arm64, PostgreSQL 17.12, Python 3.12.16, locked CI dependencies.
Elapsed time begins immediately before stopping the primary. The second
time includes lease expiry, recovery and all verification queries.

```text
synchronous streaming confirmed, standby refused admission
former primary refused admission: UNSAFE_SOCKET
3/3 receipts reconciled after 0.280s
3/3 results, stale write refused after 3.126s
both servers stopped
```

A previous run reconciled in 0.283 seconds and finished in 3.140 seconds.
These are individual observations. Both servers share a host, filesystem
and clock. The drill explicitly fences the former primary and manually
selects the new endpoint. The promoted database runs without a new
synchronous peer. Independent hosts, split-brain prevention, automatic
routing, failback, replica loss during commit and external effects during
promotion require separate tests. No production recovery bound is implied.
