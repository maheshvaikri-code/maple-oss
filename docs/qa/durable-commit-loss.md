# Losing synchronous replication during admission

2026-12-23 · [ADR-172](../adr/172-durable-execution-authority.md) ·
[Commit loss drill](../../tools/durable_commit_loss_drill.py)

## Failure reproduced

With the synchronous standby stopped, PostgreSQL committed the submission
locally and waited for replication. Cancelling that wait let pg8000 return
normally from commit with a warning in the connection's notice queue. At
`1821ddb`, MAPLE returned a successful receipt. Repeating the same key
returned the receipt in about 6 ms while the standby was still down.

Observed PostgreSQL warning fields from a direct probe

```text
b'V': b'WARNING'
b'C': b'01000'
b'M': b'canceling wait for synchronous replication due to user request'
b'D': b'The transaction has already committed locally, but might not have been replicated to the standby.'
b'R': b'SyncRepWaitForLSN'
```

Two negative controls ran in private labs before adding the role-default
check. Substituting the original transaction function and SQL let the first
call claim success. Substituting only the old SQL let replay avoid the wait.
In a third control, an error-only login default hid warnings before MAPLE
set the startup severity explicitly.

```text
old client sender received a receipt for an unconfirmed commit
new client with old schema sender did not wait for synchronous replication
minimum severity error
warning undetected sender received a receipt for an unconfirmed commit
```

## Reproduce

Use a checkout with the durable extra and PostgreSQL 17 streaming support.
Run as a non-root user with initdb, pg_ctl and postgres on PATH. The drill
creates its own private, Unix-only primary and standby. It stops both,
retaining the synthetic clusters and server log under the printed directory.

```sh
python -m tools.durable_commit_loss_drill
```

1. Start a synchronous pair. Set the sender role's client_min_messages to
   error and check that a new MAPLE connection requests warning.
2. Stop the standby. Submit a synthetic job and wait until the sender's
   COMMIT appears in pg_stat_activity with wait_event SyncRep. Cancel that
   wait on the private primary. Require COMMIT_UNCONFIRMED.
3. Read the single local receipt as the observer and verify accepted and
   queued events. Retry the same key. Cancel the second replication wait.
   Require the same refusal, unchanged history and the same local receipt.
4. Restart the original standby. Require synchronous streaming, then replay
   with the same sender, key, version and input. Compare the receipt and
   history on both servers after standby replay. Dispatch exactly one task
   and check its result.

## Final evidence

Darwin arm64, Python 3.12.16, PG 17.12 and pg8000 1.31.8. Passed twice on
fresh pairs, including this locked-CI-environment run. Both postmaster PID
files were absent after each run.

```text
private commit lab retained at /tmp/maple-commit-y3206y_5
sender connection overrides error-only role messages
new submission: COMMIT_UNCONFIRMED, one local row
offline replay: COMMIT_UNCONFIRMED, history unchanged
online replay: original receipt and history on both servers
one eligible task, one verified result
both servers stopped
```

Server log excerpts

```text
2026-12-23 09:58:16.558 CST [97356] WARNING:  canceling wait for synchronous replication due to user request
2026-12-23 09:58:16.620 CST [97375] WARNING:  canceling wait for synchronous replication due to user request
```

Black and isort checks passed. Flake8 at 88 columns reported 0. Strict
mypy with silent imports reported `Success: no issues found in 1 source file`.

## Recovery boundary

Upgrade the client and explicitly reinstall the matching schema before
relying on this protection. COMMIT_UNCONFIRMED leaves the transaction's
replication outcome unknown. Preserve the original key and input, restore
the original authority's replication protection, then resubmit identically.
Keep external work quiescent during reconciliation. An unconfirmed local
row may be absent from a promoted replica. Reconcile provider records
independently before acting on a different authority.

The drill exercises cancellation during a synchronous wait on one host.
It cannot establish a durability bound for asynchronous replication,
independent host loss, or promotion of a lagging peer.
