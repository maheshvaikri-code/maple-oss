# Controlled automatic promotion

Run `python -m tools.durable_failover_drill` from the checkout with PostgreSQL
17 binaries on PATH and the durable extra installed. It creates a fresh
local synchronous pair and retains a private temporary directory. Never point
these helpers at an existing data directory.

## Trust and order

An operator quiesces admissions, dispatch and external effects. The operator
pins the primary cluster, timeline, final WAL position, complete receipt
ledger and a single-use request in a controller outside the worker pool.
Use one stable private authority directory per pair with trusted ancestors
and local atomic mkdir and fsync. Keep the request confidential.

The [controller](../maple/durable/_failover.py) consumes the attempt before
any side effect. It compares the current synchronous pair to the pin,
orders exclusion, checks continuous control, verifies replica replay and
the receipt set, then rechecks exclusion before promotion. The adapter
must bind every operation to the same authenticated pair. It must keep
the writer disabled even if the controller exits. A later check alone
cannot establish continuous exclusion.

The drill stops the old process and quarantines its control file in a
private lab. It verifies the new timeline and exact receipts, rebuilds a
synchronous peer and checks both the previously completed result and the
recovered queued result on both nodes. See the [recovery suite](recovery-assurance.md). All processes
share an OS owner. This models an operator-approved handoff. It cannot
fence a hostile administrator, elect across partitions or recover an
unreachable writer without a trusted final watermark.

## Failure

Keep traffic closed after any error, timeout or uncertain outcome. Preserve
the marker, control file, logs and receipts. Do not retry automatically.
Confirm writer isolation from an independent control plane, inspect both
timelines, reconcile admissions, effects, authorizations and revocations,
and require an operator decision before restoring redundancy or dispatch.
Never start the old timeline alongside the promoted database.
