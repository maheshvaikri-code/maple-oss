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

## Superseding physical decision · 27 December 2026 · fda4885

**Project Reviewer grants G6 entry for the single recorded private synthetic PostgreSQL 18.7 handoff.** This supersedes the physical hold above for that exercise alone. The local decision stands. I reviewed the documentation changes since cae1839, the [trial record](../qa/studio-multisite.md#final-three-host-handoff) and the [independent site security and QA review](../qa/studio-multisite-site-review.md). The tested code remains aea08b3. I did not access the hosts or repeat the trial.

- **Criteria 1 and 4.** The failed attempts remain recorded. A fresh monitored window passed preflight under the restricted service account. The independent reviewer matched the private controller, verifier, guest and seven completed witness steps. The diskless writer exited and its volatile storage was lost before promotion. Separate checks confirmed exclusion after promotion and withdrawal of the guest scope and standby unit. The verifier shares the trusted host account. Health samples establish no continuous availability guarantee.
- **Criteria 2 and 3.** All three receipts survived fencing at the frozen replay position `0/30AC600`. Timeline 2 forked there from timeline 1. The controller checked pool parity and retired login refusal. The gateway reported 12 completions, one retry and epoch 2. All three workflows reconciled and discovery was empty. Evidence for outstanding-answer transfer, stale settlement refusal and generation 2 comes from the pinned gateway checks and independent local tests. The site transcript reports only the aggregate gateway result. The second handoff remains local.
- **Criterion 5.** README, changelog, [site checklist](../studio-multisite.md#physical-preflight-checklist), withdrawal and retrospective reflect the observed limits. No open blocker or major finding remains for this exercise.

The approval is spent. Any repeat requires fresh authorization and site checks. This decision grants no production, geographic resilience, soak, merge or publication approval.
