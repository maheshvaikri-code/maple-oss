# Phase 43 · G6 scope review

Project Reviewer · 28 December 2026 · `0c6bb307..91a109c5`

**PASS for source scope.** No blocker, major, minor or nit findings. The [brief](../briefs/workflow-benchmarks.md), [plan](../plans/workflow-benchmarks.md) and [ADR 255](../adr/255-workflow-benchmarks.md) agree with the delivered changes. Merge still requires full regression evidence, green hosted checks including the strict audit, final security clearance and the council verdict.

1. The [invoice evidence](../qa/workflow-benchmarks-invoices.json) covers six rotating rounds across 2, 4 and 8 threads. I checked the sequence, 100 warmups and 1,000 measurements per sample, percentile ordering, throughput denominators, CPU and latency medians and RSS maxima. The driver uses the existing two-tenant validation in fresh children with 60-second timeouts.
2. I checked alternating order and recomputed both engines' setup and recovery medians from the [four pairs](../qa/workflow-benchmarks-recovery.json). The reused comparator enforces approval and audits one update and two identical keys. The [local report](../qa/workflow-benchmarks.md) records eight ledger checks and discloses the unresolved Temporal diagnostics. I did not run services or inspect private ledgers.
3. The sole hosted workflow addition follows the existing load command. The [guide](../workflow-benchmarks.md) covers units, timing boundaries, failure handling and rollback. The changelog and roadmap preserve production qualification as future work. Both reports retain false release flags. No runtime, dependency, public SDK or release changes.

Independent local Python check of the two saved JSON files returned

~~~text
18 invoice samples, 4 recovery pairs, all summaries verified
~~~

`git diff --check 0c6bb307..91a109c5` emitted no output. Reviewed [G4](workflow-benchmarks.md), [independent QA](../qa/workflow-benchmarks-independent.md) and [security](../qa/workflow-benchmarks-security.md) for negative tests, bounds and remaining gate obligations.

## Integration correction · `7278ae6e..acc444d7`

**PASS for source scope.** No findings at any severity. The private lab gateway makes one fresh database request after a delayed busy response crosses the deadline. It preserves the polling budget, lease arguments, fencing and existing assertions. The three controlled-time cases cover acquisition, continued contention and revocation without a late sleep. Local pytest summary for `tests/test_recovery_gateway.py -k delayed_busy` was `3 passed, 3 deselected in 0.03s`. Disposable handoff and full regression evidence remain separate verification requirements.
