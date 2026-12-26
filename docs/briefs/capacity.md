# Phase 7 · Enterprise performance and scalability

Local candidate from c45b2a2 for operators sharing a host and durable workers sharing a PostgreSQL authority. No new dependency, remote action, schema change, release or production sizing claim.

1. Preserve strict priority among eligible tasks, FIFO within priority and queue bounds. Reclaim stale capacity on cancellation, preserve atomic retry failure and wake eligible consumers. Cache repeated type misses with bounded state and invalidate on new eligible work. Never cache permissions or payloads.
2. Add opt-in shared weighted concurrent tenant quotas to Operations. Reject excess work before dispatch, isolate tenants, release on every exit, preserve existing rate and health checks.
3. Add opt-in bounded database session reuse for durable worker pools. Never cross authority, user or pool boundaries. Clean up after shutdown and failure. Never replay uncertain work or retain failed sessions. Keep default one connection per transaction.
4. Run a bounded synthetic load across two independent local worker processes and separate database roles. Verify participation, complete results, isolation, cleanup and capacity. Report throughput and p50/p95/p99 latency. Document what is measured.
5. Gate performance in CI with reproducible benchmarks, conservative budgets and regression tests. Report before and after with workload and limits. Preserve existing checks and document rollback.
