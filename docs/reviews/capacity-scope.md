# Capacity scope review · 2026-12-26

**PASS for local G6 entry** · Project Reviewer · `c45b2a2..fe6b90e`

I compared the [brief](../briefs/capacity.md), [ADR 225](../adr/225-capacity.md) and [approved plan](../plans/capacity.md) with the 25-file diff and [qualification record](../qa/capacity.md). The plan records human approval for both optional keywords. The final public controls replace the temporary factory and retain the previous defaults. No unapproved scope, schema or dependency changes surfaced.

| Criterion | Evidence reviewed |
| --- | --- |
| 1. Queue | Queue capacity regressions cover priority, FIFO, full retries, cancellation, eligible wakeups, bounded misses, invalidation and capability checks. The regression for string subclasses closed the G4 major in beed5f0. |
| 2. Tenant capacity | Tenant tests and [independent QA](../qa/capacity-independent.md) cover shared weighted admission, tenant isolation, interruption cleanup, health and rate checks, and omitted or explicit None defaults. |
| 3. Worker sessions | Connection tests cover authority, reset, drain and uncertain outcomes without replay. Independent default probes opened three fresh sessions for three transactions. Both opt-in endpoints reused one. |
| 4. Load | Six paired trials completed 480 accepted runs. Each case required both worker roles, overload rejection, receipt replay, unique results and withdrawal. Pooled workers opened four sessions per trial. The record includes throughput and all three latency percentiles. |
| 5. Regression gates | CI adds the queue and tenant job step and requires both burst modes in durable evidence. Warm p95 was 1,125 ns against a 10 ms ceiling. The same-host comparison and [operator guide](../capacity.md) document limits and rollback. |

[Code review](capacity.md), independent QA and [security](../qa/capacity-security.md) closed their findings through d9989a6. Later changes through fe6b90e touched documentation only. README, operator references and the unreleased changelog cover the public changes. The tree was clean before filing this verdict. The range passed git diff --check.

Selected output from central QA, reviewed here without rerunning the suites

~~~text
durable: 911 distinct passing tests
capacity: 26 distinct passing tests
Success: no issues found in 226 source files
Success: no issues found in 12 source files
5557 passed, 7 skipped, 5 subtests passed in 292.59s (0:04:52)
~~~

The seven recorded skips concern NATS driver availability, transport policy and absent protobuf. Local qualification makes no production sizing claim. Current advisory checks remain outstanding before release. Protected merge, tagging, promotion and deployment require their separate enterprise gates.
