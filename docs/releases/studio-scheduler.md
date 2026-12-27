# Phase 21 • Private checkout qualification

Unreleased on feat/studio-distributed-scheduler. Runtime candidate 3136005. The [operator guide](../studio-scheduler.md), [regression record](../qa/studio-scheduler.md) and [site run](../qa/studio-scheduler-site.md) define qualification. No SDK version, external release, merge, tag, hosted CI or production rollout.

## Admission and stop conditions

Use one dedicated synthetic database, trusted local directories, independent host pins and bounded repeatable handlers. Verify backup custody, stable clock and primary identity before admission. Start with the three-job local example. Stop on unexpected assignment, stale controller activity, clock rollback, storage uncertainty, capacity alarms or credential drift. Never use the generic SSH launcher to bypass a site wrapper.

## Withdrawal

Stop admission and both controller processes. Verify withdrawal of worker sessions and preserve the input, private roster, scheduler database and WAL according to operator retention policy. Reconcile reservations and pending decisions before a new exercise. Remove the Studio scheduler option and connection settings. Use the prior checkout at eb82941 for Phase 20 local batches. Do not feed its SQLite command a PostgreSQL snapshot or restart a superseded writer. No core migration needs reversal.

## Open work

Independent physical controller and database recovery, production host isolation, credential lifecycle, durable decision history, human accessibility review and the deferred 24-hour soak require separate qualification. Remote clients ran fixed Python computations. MAPLE agents and the scheduler remained on the Mac during the physical handoff.

## Decision

[Independent scope review](../reviews/studio-scheduler-scope.md) approved private synthetic checkout use only. Accepted 3136005 with the documented limitations. No publication or production authorization.
