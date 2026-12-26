# Capacity work packages

[Acceptance criteria](../briefs/capacity.md) and [design](../adr/225-capacity.md). No new dependencies. No change to public defaults.

- Queue worker owns maple/task_management/task_queue.py and tests/task_management/test_queue_capacity.py for criterion 1. Existing signatures and priority semantics frozen.
- Admission worker owns maple/operations/runtime.py and tests/operations/test_tenant_capacity.py for criterion 2.
- Database worker owns maple/durable/db.py, maple/durable/pool.py, maple/durable/_connections.py and tests/durable/test_connection_capacity.py for criterion 3.
- Integration owns criteria 4 and 5, verification, documentation and commits. Reuse durable_db and existing role fixtures. Use 40 runs for four slots. Compare connection churn with the same synthetic work. Benchmark a 1,000-task backlog with 100 warmed misses. Require fewer than 10 ms per warmed miss at p95 plus deterministic guards against rescanning and leaked capacity. Independently review the combined result.
