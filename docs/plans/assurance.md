# Phase 8 work packages

[Criteria](../briefs/assurance.md) and [ADR](../adr/226-assurance.md). Each worker exposes a private _qualify() returning dict[str, int] only after successful checks and shutdown. Elapsed metrics are positive integer nanoseconds from perf_counter_ns. Each module remains independently executable. No test may rely on a live shared service or change a public API.

- Restore owns tools/durable_restore_drill.py and tests/durable/test_assurance_restore.py. Criterion 1. Return recovery_ns, acknowledged, recovered, verified_files. Measure from beginning restore through verified queued result. Keep existing helper signatures used by other labs.
- Failover owns tools/durable_failover_drill.py and tests/durable/test_assurance_failover.py. Criterion 2. Return recovery_ns, acknowledged, recovered, replicas (one replacement), refusals (two). Measure from controller start through replacement result. Preserve existing refusal paths.
- Rolling owns tools/durable_rolling_drill.py and tests/durable/test_assurance_rolling.py. Criterion 4. Use baseline 7783d26de0cd3257d7e6c7c3f82d961260773118 from existing guarded drill via git archive. Return probes, completed, overlaps (two), worst_probe_ns. Verify multiple successful end-to-end probes with both transitions, no retries hiding failed probes. Test on private disposable clusters only.
- Integration owns criteria 3 and 5. Reuse partition and wire-cut labs. Gate exact evidence shapes, timing and cardinality, negative tests, durable CI, operator guide and qualification record. Run real upgrade script from a Git checkout. Keep all lab controls scoped to generated paths. No publication.
## Qualification decision

Use fixed scenarios in this order. Each row must have the exact keys below. Values are built-in integers only. Missing, extra or boolean values and over-budget observations fail qualification. Lab targets apply per scenario, with a 60-second inclusive ceiling. Emit a versioned JSON summary only after every check passes. Never accept a user-supplied evidence file or database target.

| Scenario | Required evidence |
| --- | --- |
| restore | recovery_ns, acknowledged=2, recovered=2, verified_files positive |
| failover | recovery_ns, acknowledged=2, recovered=2, replicas=1, refusals=2 |
| partition | recovery_ns, acknowledged=1, recovered=1, provider_calls=2, updates=1 |
| wire | precommit_rows=0, recovered=1, conflicts=1 |
| rolling | probes=7, completed=7, overlaps=2, worst_probe_ns within budget |
| upgrade | guarded_upgrade=1, prior_client=1, rollback_verified=1 |

Wire cuts cover unacknowledged submissions, so they contribute no acknowledged receipts to the loss denominator. The guarded SQL script remains a separate migration test even when run by the aggregate. Rehearse the prior-client path only from a trusted checkout with the pinned history available. The existing replication, cancellation and fleet checks remain mandatory.
