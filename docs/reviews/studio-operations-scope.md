# Phase 17 · G6 entry review

Project Reviewer · 26 December 2026 · Private synthetic development

**G6 entry approved for private synthetic development only.** Reviewed `aa8416c..9a47e06` against the [brief](../briefs/studio-operations.md), [ADR 235](../adr/235-studio-operations.md), [contracts](../plans/studio-operations.md) and [verification matrix](../plans/studio-operations-verification.md). This review relies on filed evidence. I ran no tests.

| Criterion | Evidence and limits |
| --- | --- |
| 1. Operator access | [Independent QA](../qa/studio-operations-independent.md) exercised workspace scope, invalid authorization, administrator separation and revocation. [Security](../qa/studio-operations-security.md) confirmed session rechecks and no idle extension. [Browser checks](../qa/studio-operations.md) cover expiry and draft preservation. |
| 2. Source health | Independent QA measured workspace agent and workflow counts, empty results, stale data and recovery. With the reporting login disabled, policy counts and 6,120 tokens remained visible while runtime became unavailable. Policy counts are tenant-wide. |
| 3. Trace inspection | Independent QA checked missing, ambiguous and cyclic parents, cross-producer links, missing measurements, tenant rejection and truncation at 20 traces and 40 spans. [Trace evidence](../qa/studio-operations-trace.png) supplements the keyboard and error-filter checks. Operators must dedicate one ledger to each workspace because events identify only the tenant. |
| 4. Incident handling | [G4](studio-operations.md) confirmed that pruning preserved the warning until a complete clean sample. Independent QA exercised escalation, cooldown and recovery. Security verified one immediate transient read retry per source, no workload writes and no external alerts. |
| 5. Capacity | Independent QA checked rounding, empty and full ledgers, incomplete history and a 110-minute synthetic estimate. The [guide](../studio-operations.md) explains the 15-minute event rate, row slots and limitations. [Projection measurements](../qa/studio-operations.md) extend to 100,000 events. |
| 6. Isolation and recovery | The [site record](../qa/studio-operations-site.md) documents one capped KVM client in the approved window and a separate Mac repeat. Each saw four healthy, four unavailable and four restored runtime samples. The remote trial predates the pruning and polling fixes. Only the local repeat used b5fb548. Neither exercise establishes remote server failover or a host outage. |

## Completion audit

The G4 major and minor findings closed in 298bdb4. Independent QA recorded 42 focused passes and a clean native browser exit at b5fb548. The G4 runner required termination after assertions. Security signed off for local synthetic use. No outstanding major findings, blockers in the implementation or waivers appear in these reports. The changes after b5fb548 through 9a47e06 contain documentation and evidence only.

The [withdrawal procedure](../releases/studio-operations.md) preserves all stores and removes the two new arguments before restarting aa8416c. The README, Unreleased changelog, operator guide, work history and focused static checks are filed. The diff stays within the monitoring, lab, testing and documentation scope. The evidence does not authorize real records, a protected merge, publication or deployment. Final commit and clean-tree confirmation belong to the integrating owner.

The [clean archive regression](../qa/studio-operations.md#clean-archive-regression) at b5fb548 closes the evidence hold. The separate 51-pass run covers the five dependency-dependent skips. Two transport capability exclusions remain. The pytest-asyncio deprecation warning is recorded.

~~~text
5855 passed, 7 skipped, 5 subtests passed in 311.36s (0:05:11)
~~~
