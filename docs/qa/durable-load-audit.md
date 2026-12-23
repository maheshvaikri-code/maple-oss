# Offline audit of the 24-hour durable load

Use this procedure after the [timed harness](../../benchmarks/durable_load.py)
exits and the lab stops. It covers the [steady-load gate](../plans/durable-runtime.md#release-gates).
The light soak and duplicate-key count run have different acceptance criteria.
This is a procedure, with no measured result.

## Identify one run

Keep the original command, revision, machine and database settings, start and
finish times, process exit status, stdout JSONL, stderr and private ledger
together. Record file sizes and SHA-256 digests. The harness creates
`ledger.sqlite` in a temporary directory whose name starts with the workspace.
Match its original path to the final JSON `ledger` and its workspace to every
progress event. Keep any journal or WAL files with the original. If recovery
is required, stop the audit and preserve the files for investigation.

Require exit zero, a final report without `error`, and all of the following.

| Report fields | Required for the reference profile |
| --- | --- |
| `settings.seconds`, `rate`, `workers`, `step_ms` | 86400, 25, 8, 50. Timed mode ignores `settings.count`. |
| `scheduled`, `calls`, `succeeded` | 2,160,000 each |
| `mix`, `missed` | Only `new` with 2,160,000 calls and zero missed |
| `admission_seconds`, `total_seconds` | At least 86,400 for admission. Total includes drain and must be at least admission. Neither includes the final audit. |

Report both measured rates. Inspect progress in order for elapsed-time gaps,
changes in calls per second, sustained growth in active runs, lock waits,
thread counts and minimum free bytes. The single submitter can catch up in
bursts. Receipt time begins at the submit call and excludes schedule lag.
A complete count alone cannot establish steady pacing.

## Check the retained ledger

Set `LEDGER` to the absolute path of a closed, consistent copy. This command
uses only local SQLite in read-only mode. Allow scratch space for sorting.
Keep the output and require a successful command exit.

```sh
sqlite3 -readonly -bail -header "$LEDGER" <<'SQL'
PRAGMA integrity_check;
SELECT count(*) AS rows, count(DISTINCT key) AS keys,
       count(DISTINCT run) AS runs,
       sum(CASE WHEN key = printf('%d', CAST(key AS INTEGER))
                 AND CAST(key AS INTEGER) BETWEEN 0 AND 2159999
                 AND length(trim(run)) > 0 THEN 0 ELSE 1 END) AS bad_ids,
       sum(CASE WHEN typeof(receipt) IN ('real','integer')
                 AND typeof(start) IN ('real','integer')
                 AND receipt >= 0 AND receipt < 1e999
                 AND start >= 0 AND start < 1e999 THEN 0 ELSE 1 END) AS bad_times,
       sum(receipt < 250) AS receipts_under_target,
       sum(start < 2000) AS starts_under_target
FROM receipts;
WITH ordered AS (
    SELECT row_number() OVER (ORDER BY receipt) AS rank, receipt AS ms
    FROM receipts
)
SELECT rank, ms FROM ordered WHERE rank IN (1080000,2052000,2138400);
WITH ordered AS (
    SELECT row_number() OVER (ORDER BY start) AS rank, start AS ms
    FROM receipts
)
SELECT rank, ms FROM ordered WHERE rank IN (1080000,2052000,2138400);
SQL
```

Require `ok`, exactly 2,160,000 rows, keys and runs, and zero bad IDs and
times. Together these check the entire decimal key range. Compare the three
nearest ranks in each result to p50/p95/p99 in `receipt_ms` and
`ready_to_start_ms` using the harness's Python `round(value, 3)`. Use the
unrounded counts for the strict latency gates. At least **2,052,000**
receipts must be under 250 ms and **2,138,400** starts under 2,000 ms.
The frozen 64a1e18 harness did not enforce these thresholds. Subsequent
reference runs enforce both on unrounded values and report
LATENCY_TARGET_MISSED. Other load profiles remain exploratory.

## Interpret failures and limits

- The harness streams PostgreSQL in batches of 2,000. The first fetch can
  include join startup. Each statement has an 8-second timeout, locks have
  a 3-second timeout and the driver has a 10-second socket timeout. Preserve
  server logs for diagnosis. A generic `DATABASE_ERROR` cannot identify the cause.
- SQLite commits all start times together after matching authoritative
  successes, completed echo outputs and checking for discoverable workers.
  An interrupted audit can leave every start NULL. Preserve partial receipts
  and mark verification incomplete. Never fill missing times from averages.
  The socket-volume reserve check stops before drain and cannot guarantee
  space for the SQLite journal, six percentile sorts or PostgreSQL temporary files.
- A retry changes `available_at` while retaining the first `started_at`.
  The updated single-attempt audit rejects repeat generations, negative and
  non-finite delays. Check these separately on the frozen workload.
  The ledger contains neither attempt history nor server timestamps.
- Keep a separate verdict for backlog, leases and waiters. Progress samples
  capture database-wide lock waits for the application at intervals. They
  cannot rule out intervening waits or prove a clean shutdown. Use retained
  end-of-run evidence for outstanding work, live leases and pending waiters.
  Without that evidence, mark those checks unverified. Offline SQLite cannot
  repeat the PostgreSQL reconciliation or establish host failover.

Record results, gaps and failures in the [QA report](durable-runtime.md).
Keep the lab stopped and retain failed evidence for the runtime owner.
