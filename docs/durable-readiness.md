# Review a standby or a retention window

Use these read-only checks with the [durable runtime](durable-runtime.md)
on PostgreSQL 17. Both reports are advisory. Treat an exception, timeout,
missing evidence or stale observation as a stop. Neither function changes
topology, grants, receipts, audit history or retention policy.

Use a trusted database operations login over a private socket or verified
TLS. It needs schema usage and visibility across the selected database.
For promotion it needs SELECT on runs (run_id, state) and tasks (state).
For retention add runs (created_at, revision, workspace), tasks (run_id),
events (run_id, revision, kind, occurred_at), permission to call
maple_v1.allowed and a workspace operator grant. Never grant table access
to application logins. These privileges expose operational metadata across
workspaces even though the retention function filters one workspace.

## Before promotion

1. Freeze submissions, decisions, workers and other writers. Capture the
   final flush position with `SELECT pg_current_wal_flush_lsn()::text`
   on the quiescent primary. Keep an independent receipt ledger. Confirm
   synchronous replication and durability settings from primary records.
   If the final watermark cannot be established, escalate to the database
   incident lead and keep dispatch stopped.
2. Fence the old writer independently, including preventing restart. A lost
   connection is insufficient. Verify the physical cluster system identifier,
   timeline ancestry, candidate host and database against trusted records.
   WAL positions are only comparable on the verified history. Keep fresh,
   timestamped proof for this incident. The Python flags are operator
   attestations. The library cannot authenticate them or validate the
   history, timestamps or completeness of the external records.
3. Point the durable environment at the candidate. Inspect the default
   blockers before supplying any evidence.

```python
from maple.durable.db import Database
from maple.durable.readiness import promotion_report

candidate = Database.from_env()
print(promotion_report(candidate))
```

Pass `writer_fenced=True` and `dispatch_stopped=True` only after verification.
Set `required_lsn` to the final primary flush position and `receipt_ids`
to a tuple of unique lowercase UUID strings from the independent ledger
for **every workspace in this database**. The bound is 100,000 IDs. An
empty tuple asserts a verified empty ledger. A missing ledger always blocks.

The check compares both directions of the ID sets, checks recovery mode,
fsync, full page writes and unpaused replay through both the watermark and
received position. Leased tasks, uncertain tasks and runs requiring
reconciliation block review. Reconcile those with provider evidence.
Keep dispatch stopped for any blocker. Recollect evidence after any
state change. An empty blocker tuple still requires manual review of
full receipts, results, external effects, other databases on the cluster
and any separate coordination or memory state. Never automate promotion
from this report. Follow the [recovery drill](qa/durable-replication.md)
for the separate reconciliation and restart procedure.

## Review potential archives

On the established authority, use the approved window for the workspace.
The example uses 30 elapsed 24-hour days.

```python
from maple.durable.db import Database
from maple.durable.readiness import retention_report

report = retention_report(Database.from_env(), "lab", keep_days=30)
print(report.held, report.candidate_count, report.candidates)
```

Choose 1 to 36,500 whole days. The report counts all held runs and all
candidates, returning at most 100 candidate IDs in lexical order. A candidate
must be terminal with closed tasks, a contiguous dated event history from
acceptance to the terminal revision, and both creation and latest event
strictly older than the window. Protect the output as operational metadata.
Keep receipts and audit evidence intact. Check holds, provider records,
backup and restore requirements, and replay obligations independently.
No archive, redaction or deletion is implemented. To stop using the reports,
stop invoking them. There is no schema migration to reverse.

## Reproduce locally

Use the isolated [durable CI setup](../.github/workflows/durable.yml)
with PostgreSQL 17 tools, the durable extra, a disposable test database
and an unprivileged OS account. Run
`MAPLE_TEST_HARNESS_DRILL=1 MAPLE_TEST_POSTGRES=1 python -m pytest tests/durable/test_readiness.py -q -o addopts=`.
The standby test creates its own private Unix-only primary and replica,
stops both and retains the lab under `/tmp/maple-readiness-pair-*`.
It never promotes the replica. This single-host test cannot establish
independent power fencing or production failover readiness.
