# Capacity work packages

[Acceptance criteria](../briefs/capacity.md) and [design](../adr/225-capacity.md). No new dependencies. No change to public defaults.

- Queue worker owns maple/task_management/task_queue.py and tests/task_management/test_queue_capacity.py for criterion 1. Existing signatures and priority semantics frozen.
- Admission worker owns maple/operations/runtime.py and tests/operations/test_tenant_capacity.py for criterion 2.
- Database worker owns maple/durable/db.py, maple/durable/pool.py, maple/durable/_connections.py and tests/durable/test_connection_capacity.py for criterion 3.
- Integration owns criteria 4 and 5, verification, documentation and commits. Reuse durable_db and existing role fixtures. Use 40 runs for four slots. Compare connection churn with the same synthetic work. Benchmark a 1,000-task backlog with 100 warmed misses. Require fewer than 10 ms per warmed miss at p95 plus deterministic guards against rescanning and leaked capacity. Independently review the combined result.

Integration contracts for internal development

- maple.durable._connections._pooled(db, limit) is a private context manager yielding a Database usable by existing run_pool. Bounded local reuse is restricted to the worker scope. No pooling of setup or admin connections.
- maple.operations.runtime._TenantCapacity(limit) is a private host-owned weighted limiter shared across Boundary instances. Use a private factory _limited_boundary(tenant, capacity, **options) until any approved public wiring. Boundaries with no capacity retain their behavior.
- No changes to existing public signatures without explicit approval. Unit tests and integration can exercise the private implementations independently.
### Load test contract

Use pytest durable_db only. Execute an identical fresh and pooled burst with a unique workspace per case. Assign maple_test_client and maple_test_worker to different spawn processes running two run_pool slots each. Barrier the first four calls so both processes must participate. Include 40 accepted submissions, reject number 41 with OVERLOADED before workers start, check idempotent receipt replay, verify every unique result, role, single claim, terminal success and registry withdrawal. Bound joins and terminate only test children on failure. Record nearest-rank p50, p95 and p99 from enqueue to durable success, elapsed throughput from first submit to observed completion, and connection opens per worker principal. Gate pooled opens at four total for two processes with limit two each. No relative time threshold between modes. Give the run 60 seconds, independent of any single stalled worker.

### Approved public wiring

The user approved both optional keyword arguments during integration. Boundary accepts tenant_capacity, a shared TenantCapacity(limit) instance, and run_pool accepts connection_limit from 1 to 32. Omission or None preserves each previous default. The two-process qualification must exercise the public pool argument directly. Callers select tenant identities and costs. No environment switches or global state.
