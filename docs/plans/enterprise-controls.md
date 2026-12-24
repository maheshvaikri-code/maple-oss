# Enterprise controls implementation and checks

Use existing interfaces only across packages. No shared schema edits.
Each package owns a private module or tool, matching tests and usage guide.

1. Failover. Automate a disposable PostgreSQL promotion under independently
   held exclusion. Verify current cluster, WAL and receipts. Refuse stale,
   concurrent, ambiguous and unfenced requests. Run a real local drill.
2. Rotation. Coordinate multiple live TLS broker endpoints. Prove old
   sessions are evicted, old credentials rejected and fresh delivery works.
   Fail closed on partial completion. Run a real local drill.
3. Workflow. Persist conditional selection and coordinate an external
   effect with stable keys across retry. Reject invalid routes and
   conflicting replay. Exercise on real local PostgreSQL.
4. Custody. Verify independent archive ingestion, retention and hold rules
   under replay, gaps, tampering and unauthorized scope. No purge.
5. Streams. Resume a bounded ordered stream after interruption with
   scoped durable progress and linked traces. Exercise replay and isolation.
6. Delivery. Wire hosted checks and rehearse rollback on disposable state.
   Record local and hosted outcomes separately.

Integrate once, review independently, run the full regression and package
private artifacts. Site controls need independent operator evidence.
