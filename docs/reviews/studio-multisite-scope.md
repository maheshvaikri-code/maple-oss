# Phase 24 G6 entry review

**Project Reviewer · 27 December 2026 · 49f76d4..cae1839**

**Sign off on private local qualification only. Hold physical handoff qualification.** The [brief](../briefs/studio-multisite.md) makes physical execution conditional. No waiver, site authorization, merge or publication follows from this decision.

| Criterion | Evidence and decision |
| --- | --- |
| 1. Single-use handoff | [G4](studio-multisite.md) and [G5 security](../qa/studio-multisite-security.md) cover the trusted local witness. [Independent QA](../qa/studio-multisite-independent.md) interrupted every stage and observed refusal after uncertain promotion. Approval is simulated and the local witness is temporary. |
| 2. Replication and authority | Independent QA exercised role, identity, replay, five tables and sequence divergence. Both promotions required writable descendant readback. Sequence parity compares the WAL reservation ceiling. |
| 3. Recovery | The [recorded drill](../qa/studio-multisite.md) traversed timelines 1, 2 and 3. Separate gateways recovered 12 jobs with one retry and stale settlement denial. The cold rebuild moved a drained pool to epoch 3 with generation 2. |
| 4. Lab limits | Local PostgreSQL 17 passed. The independent Linux fence rehearsal succeeded separately. KVM workspace creation failed before database startup. No physical promotion or recovery was demonstrated at this revision. |
| 5. Documentation and exclusions | [README](../../README.md), [guide and diagrams](../studio-multisite.md), [withdrawal](../releases/studio-multisite.md), [changelog](../../CHANGELOG.md) and [retro](../retro/2026-12-27-studio-multisite.md) describe the private exercise and limits. Changes stay within the planned tools, tests and documentation. |

I checked the [plan](../plans/studio-multisite.md), [ADR](../adr/242-studio-multisite.md) and diff. Only documentation changed after the independently reviewed code at aea08b3. No open local blocker or major finding appears in the reports. Recorded checks cover the eight changed Python files and the full suite without coverage. I audited those records without rerunning the suite.

```text
6211 passed, 7 skipped, 5 subtests passed in 383.87s (0:06:23)
```

## Remaining gates

The previous authorization was consumed. Require fresh operator approval, live monitoring and all [site checks](../plans/pool-site.md), including effective workspace access. Require independent proof of fencing and restart exclusion for the actual writer before a promotion decision. Record timeline, pool and credential reconciliation, stale denial, withdrawal and independent cleanup checks. Review the separate controller and results before expanding sign-off. Geographic independence, production readiness and sustained availability remain unqualified.
