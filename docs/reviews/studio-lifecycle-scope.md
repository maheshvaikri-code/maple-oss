# Phase 22 • Independent G6 entry

[ROLE: Project Reviewer] · 2026-12-27

**Approved for private synthetic checkout at `869b69a` only.** Audited `f897239..869b69a` against the [brief](../briefs/studio-lifecycle.md), [ADR 240](../adr/240-studio-lifecycle.md) and [plan](../plans/studio-lifecycle.md). I inspected the independent reports, operator instructions and local run logs without rerunning the suite or contacting remote hosts.

| Criterion | Evidence and limits |
| --- | --- |
| 1. Submission and reuse | [Independent QA](../qa/studio-lifecycle-independent.md) observed two completions on one start after a duplicate submission. It also tested changed payloads, saturation and bounded replacement. [SSH rehearsal](../qa/studio-lifecycle-site.md) showed one replacement and zero active sessions after drain. |
| 2. Controller recovery | [Site exercise](../qa/studio-lifecycle-site.md) recorded scoped aroora takeover in 3.074 seconds with one monitored KVM session, a fenced stale settlement, 12 completions and one recovery. The Mac gateway and authority stayed online. This was a development snapshot with no immutable source record. The final local replay recovered one job in the same scenario. Physical qualification of the exact candidate remains unproven. |
| 3. Credentials | [Security review](../qa/studio-lifecycle-security.md) covered server-side custody, binding checks, revocation and redaction. Independent QA rejected old tokens and changed bindings and observed one winner in concurrent staging. |
| 4. Managed decisions | [Verification](../qa/studio-lifecycle.md) covers two accounts, rejection, all four operations, keyboard confirmation, expired state and a failed request. Independent database checks retained 22 actor records with only 20 redacted events displayed. |
| 5. Limits and withdrawal | The site record measures four 64-job batches at each of one, four and sixteen local hosts. The [guide](../studio-lifecycle.md) bounds the workload and [withdrawal plan](../releases/studio-lifecycle.md) covers drainage, fencing and reconciliation before returning to the prior scheduler. |

## Scope and completion

The [G4 reviewer](studio-lifecycle.md) verified the three-host retry correction at `1ef30ec`. No open major finding, security veto or waiver. Security accepted two low subprocess findings for the trusted lab. Refresh cached advisory data before any release. Subsequent candidate changes made the expected test set explicit and updated README, CHANGELOG and the guide. The extra Studio message handling supports the planned confirmation and failure paths. No SDK, dependency or packaging changes appear in the diff.

The verification record includes formatting, fatal lint, type checks, the operator example and browser results. I checked the final archive run and the overlapping complementary environment separately.

~~~text
6148 passed, 7 skipped, 5 subtests passed in 331.98s (0:05:31)
51 passed in 0.28s
~~~

Five skips depend on NATS or protobuf availability. Two transport checks require an unadvertised security capability. The complementary run overlaps the primary suite.

Review and QA records added after the candidate are documentation only. The Release Manager must commit the remaining gate records and verify a clean tree at closeout. This decision grants no protected merge, tag, deployment, database promotion, renewed site access or external release. Sustained load and gateway loss remain untested.
