# Phase 11 scope audit

**Project Reviewer · 26 December 2026 · G6 entry approved for local qualification.**
Reviewed `945838c..7f6da96` against the [brief](../briefs/governance-ops.md),
[plan](../plans/governance-ops.md) and [ADR 229](../adr/229-governance-ops.md).
The CISO and Head of Data signed the design. Enterprise and startup profiles apply.

| Criterion | Evidence accepted |
|---|---|
| 1. Independent decisions | [G4](governance-ops.md) and [independent QA](../qa/governance-ops-independent.md) cover comparison, rejection, login separation, stale versions and competing approvals. [Separate console processes](../qa/governance-ops.md#recovery-and-operator-continuity) recovered the same pending confirmation after promotion and refused self-review and replay. |
| 2. Grant lifecycle | Independent QA observed two grants, continued access after rejection, denial on the running node after approved removal, and expiry during acknowledgement. Issuer accounts and keys remain external. |
| 3. Monitoring | Independent QA verified redaction, counts, expiry, version and same-version content drift, exit 3 and authority failure. The [guide](../governance-ops.md) assigns independent baseline custody and explains separate reads. |
| 4. Recovery | [Local verification](../qa/governance-ops.md) recorded writer-loss denial, refusal of stale acknowledgement, version 2 with one grant, and counts rising from one to two per outcome after recovery. |
| 5. Bounded clients | The [site record](../qa/governance-ops-site.md) documents operator approval for the capped cloud job, separate round-trip and server timings and 24 allows plus 24 denials per Linux client. The Mac hosted policy execution and storage. |

## Evidence and limits

I checked the committed history, file scope and documentation. The tree was
clean before this report and `git diff --check 945838c..7f6da96` emitted
no diagnostics. Only documentation changed after regression at `6143410`.
The [QA record](../qa/governance-ops.md) includes formatting, lint, typing,
packaging and the following full-suite result. I reviewed existing evidence
without restarting labs or remote jobs.

~~~text
5716 passed, 7 skipped, 5 subtests passed in 305.74s (0:05:05)
~~~

All seven conditional skips predate this phase. G4 recorded all 37 new cases
passing. CI evidence checks, README, operator guidance and the Unreleased
changelog match the plan. No public API, dependency or license change,
unapproved scope expansion, unresolved major finding or waiver identified.

[Privacy](../qa/governance-ops-privacy.md) covers synthetic data only.
[Security](../qa/governance-ops-security.md) dispositioned the temporary
directory warning locally and requires strict advisory review before release.
Hosted CI and release security sign-off remain outstanding. This scope
decision grants no protected merge, tag, promotion or production approval.
