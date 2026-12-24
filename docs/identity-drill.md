# Rehearse identity rotation during PostgreSQL promotion

Run from a source checkout as a non-root user on Unix with Python 3.11+
and the durable driver installed. Put PostgreSQL 17 binaries on PATH.

```sh
python -m tools.durable_identity_drill
MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -o addopts= -q tests/durable/test_identity_drill.py
```

The tool uses two temporary data directories under a private directory in
the system temporary area. Use a short local TMPDIR without spaces or quotes. It accepts no DSN. PostgreSQL listens only on private Unix sockets.
The lab trusts the local owner and replication user and requires SCRAM for
both application identities. Random passwords and the client receipt ledger
live in process memory. The tool stops both servers and removes its lab on
normal exit. Capture the exit code and the three milestones. Any error or
missing milestone fails the drill.

1. A submitter commits a run. A second connection under that identity stays
   open during NOLOGIN and removal of its scoped grant. A new submission
   through that connection must return FORBIDDEN before backend termination.
2. A distinct submitter receives a fresh credential and commits another run
   with a synchronous peer. The retired login and the replacement using the
   old password must receive SQLSTATE 28000 and 28P01 respectively. The
   primary must stop successfully, lose its PID file and refuse admission
   before the standby can promote.
3. The promoted peer repeats the credential checks. The two stored receipts
   must match the client ledger exactly before and after an idempotent
   replay under the replacement login.

This tests one host, one driver and a planned shutdown. It does not qualify
a network partition, a shared pool, independent storage, site loss or the
survival of the in-memory ledger through client failure.

## Separate-host rehearsal

Use an approved isolated test pair with separate power, storage and network
failure domains, plus an independent observer. Never copy the lab trust
rules to a network deployment. Keep ordinary admission and workers stopped.

1. Record a cutover ID, host identities and timeline. Check verified TLS,
   SCRAM, restricted replication access and independent fencing control.
   Confirm only A is writable. Check B returns true for
   `SELECT pg_is_in_recovery()` and A reports B streaming with
   `sync_state='sync'` in pg_stat_replication. Require fsync, full page
   writes and synchronous commit on.
2. With synthetic inputs, repeat the first milestone on A. Keep the test
   session open across revocation. Drain pools, terminate every retired
   backend and verify none remain in pg_stat_activity on either host.
   Revoke old secrets at their source. Never reuse the principal name.
   Issue a separate scoped login through the credential manager. Test both
   refusals and the new submission. Store both acknowledgements and the
   current grant inventory outside the pair under separate custody.
3. Freeze test writes. Record A's pg_current_wal_flush_lsn() and wait
   for B's pg_last_wal_replay_lsn() to reach it on the same timeline.
   Abort on timeout or uncertain commits. Disable automatic restart of A,
   stop it and independently confirm power or storage fencing. Probe all
   client routes to A. A failed connection alone cannot authorize promotion.
4. With the fence confirmed, promote B through the approved controller.
   Verify recovery ended and record its new timeline. Repeat milestone 3
   against B and verify A stays fenced. Compare the independent inventory
   and acknowledgements using [reconciliation](reconcile.md), then check
   the [audit sequence](audit.md). Preserve restricted evidence with UTC
   times and fence confirmations. Exclude secrets and payloads from logs.

On any discrepancy, keep both sites closed to clients, preserve the fence
and escalate to the incident commander. Never restart A on its old timeline.
Require a reviewed rebuild and restored synchronous redundancy before any
separate decision to reopen traffic. The drill never resumes service.
