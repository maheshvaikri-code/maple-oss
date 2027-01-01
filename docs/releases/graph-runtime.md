# Registered graphs · local release candidate

This [opt-in installation](../registered-graphs.md) requires a dedicated PostgreSQL authority and operator-supervised workers. The optional installer adds a candidate index and two restricted routines. Schedule installation before new grants in a maintenance window. Rehearse on a private copy first. No changes to core migration checksums.

For rollback, disable submissions and detach the listener. Drain workers at transition boundaries. Inspect outstanding leases, pending approvals and dispatched effects with a separate operator. Retain the database and handler artifacts. A return to the previous application build leaves registered runs parked. Never send them through an earlier implementation. Restore matching pins and verify evidence before resuming. Reconcile uncertain effects independently.

No public rollout, live provider, multi-host failover or sustained throughput qualification is included.
