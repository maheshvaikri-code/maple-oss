# Studio Control Center · G6 entry review

**Signed by Project Reviewer on 2026-12-27 for private synthetic development only.** Reviewed `e4f90a9..dedffcb` against the [brief](../briefs/studio-control.md), [implementation contract](../plans/studio-control.md), [verification plan](../plans/studio-control-verification.md) and [ADR 236](../adr/236-studio-control.md). The final commit after the verified implementation at `8269020` contains documentation and screenshots only. This audit used filed evidence without rerunning tests.

| Criterion | Evidence supporting acceptance |
| --- | --- |
| 1. Scoped recovery | [Independent QA](../qa/studio-control-independent.md) verified reopening, isolation and contention. The [integration drill](../qa/studio-control.md) recovered a pending decision in a second process. The eight-cluster exercise retained 11,520 minutes and capped each history at 200 records. |
| 2. Thresholds and local outbox | Independent QA covered thresholds, repeated observations, reminders, recovery and JSON download with unique IDs. The restart drill preserved IDs. The [guide](../studio-control.md) documents distinct east and west rules. |
| 3. Sampled targets | Independent metrics checks verified signed budgets, missing observations and both target comparisons. The guide explains how gaps affect coverage. |
| 4. Usage snapshots | Metrics checks covered duplicate minutes, partial usage, integer precision and 1,440 minutes crossing 25 UTC hours. [G4](studio-control.md) reviewed the projection. The guide warns against summing rolling windows. |
| 5. Independent decisions | Independent QA verified rejection, expiry, replay, separate accounts and critical bypass. [Security](../qa/studio-control-security.md) recorded denial after a mid-sample downgrade. The restart drill confirmed critical delivery during a pause. |
| 6. Fleet usability | Native QA verified two registered peers, stale west and fresh east, failed refresh and retry, keyboard focus, approval and export. Integrated QA recorded theme, viewport, reduced motion and CSS zoom checks. |

## Gate record

G4 closed all three major findings. G5 security and privacy accepted the synthetic boundary. No open blocker, major finding or waiver appears in the reports. [Integrated QA](../qa/studio-control.md) records formatting, lint, typing, browser checks and this final archive result.

~~~text
5903 passed, 7 skipped, 5 subtests passed in 311.44s (0:05:11)
~~~

Alternate-environment checks covered five skipped cases. Two transport policy cases remain inapplicable. The interrupted independent browser run is excluded. The focused and integrated walks exited successfully.

The changed files match the planned Studio feature, lab, tests and documentation. README, Unreleased changelog, operator instructions and [withdrawal steps](../releases/studio-control.md) are filed. The tree was clean before this review. No scope expansion or missing brief criterion identified.

Keep the milestone Unreleased. The 24-hour exercise used a simulated clock. Human accessibility certification, a live soak and production operation remain unqualified. This sign-off grants no authority for publication, real tenant data, remote jobs, external notifications, cloud use, workload repair or public SDK changes.
