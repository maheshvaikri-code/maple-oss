# Phase 20 · G6 entry review

**PASS for the private synthetic checkout preview only.** Project Reviewer, 2026-12-27. I compared dbadecc..b395c10 with the [brief](../briefs/studio-orchestration.md), [plan](../plans/studio-orchestration.md) and [ADR 238](../adr/238-studio-orchestration.md). The [release checklist](../releases/studio-orchestration.md) identifies 4f84988 as the local runtime candidate. The six files added after that revision contain review, QA and release records only.

## Acceptance evidence

| Criterion | Evidence and limits |
|---|---|
| AC1 · Fixed pool and demand | [Independent QA](../qa/studio-orchestration-independent.md) observed three completions and zero running, then three queued with both hosts drained. [Qualification](../qa/studio-orchestration.md) records 256 local jobs and 9,238 simulated waves checking tenant, skill and capacity constraints. Reservations can exceed the 16 active children. |
| AC2 · Failure policy | Independent tests exercised missing, unexpected and duplicate results and attempt exhaustion. The restart drill quarantined east and recorded attempts of 2, 1 and 1. Jobs without remaining eligible capacity can stay queued. |
| AC3 · Leadership | [G4](studio-orchestration.md) reproduced and closed the queued dispatch blocker. After takeover the old executor received only indices 0 through 15. Independent contention and stale revision checks passed. Already admitted work can still finish. |
| AC4 · Processes and recovery | Independent QA exercised isolated children, malformed replies, timeout cleanup and matching CLI and status counts. Qualification records an actual controller exit at revision 1 and standby recovery to revision 5 in 60.53 seconds. The PostgreSQL DurableWorker test ran in the final suite. |
| AC5 · Physical rehearsal | The [site record](../qa/studio-orchestration-site.md) documents pinned channels, Linux resource caps, KVM admission and withdrawal. At 4d936ef the pair completed 24 jobs and the three hosts completed 36, twelve each. At 4f84988 only the local three-process replay ran. The brief requires one monitored rehearsal. Physical takeover and remote verification of the revised scheduler remain unproven. |

## Scope and readiness

Four private tools, five test files and twelve documentation files account for the diff. The durable fixture and standby drill follow the plan refinements. No public SDK, Studio permissions, dependencies, production migrations or provisioning changed. The README, [operator guide](../studio-orchestration.md), unreleased changelog and withdrawal steps agree on checkout scope.

[Security and privacy](../qa/studio-orchestration-security.md) passed the local synthetic boundary with two reviewed low subprocess findings. The private site harness was outside that review. Cached advisory coverage ends December 25. No unresolved blocker, major finding or waiver appeared in the records.

I checked the commit range and artifacts. Both `git diff --check dbadecc..b395c10` and `git status --porcelain` produced no output at b395c10 before filing this report. The following evidence is from the qualification record at 4f84988, without a separate suite rerun for this audit.

~~~text
9 files would be left unchanged.
Success: no issues found in 9 source files
0
FORMAT_TYPES_FATAL_LINT_OK
6074 passed, 7 skipped, 5 subtests passed in 316.41s (0:05:16)
51 passed in 0.27s
~~~

The lint check covered fatal selectors. The 51 alternate-environment checks overlap the suite and address five conditional skips. Two transport security capability exclusions remain. This sign-off grants no further site window, protected merge, publication, GOLD promotion or deployment. The 24-hour soak remains deferred.
