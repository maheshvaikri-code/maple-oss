# Phase 5 persistence scope review

**G6 local entry signed by Project Reviewer, 26 December 2026.** Reviewed `6cac064..6a44052` against the [brief](../briefs/persistence.md), [ADR 223](../adr/223-persistence.md) and [plan](../plans/persistence.md). The brief excludes publication and production operations.

## Acceptance evidence

| Criterion | Evidence and disposition |
|---|---|
| 1. SQLite version integrity | Met. [Qualification](../qa/persistence.md) records `commits 1 mismatches 7` across processes. State regressions cover set and delete races, legacy rows, reopen, recreation, stale tokens and atomic failure. [Independent QA](../qa/persistence-independent.md) reproduced the clock fault and verified its correction. |
| 2. SQLite bootstrap | Met for the dedicated stores in the [inventory](../persistence-inventory.md). The bootstrap matrix checks partial schemas, foreign IDs and future versions across nine initializers. Qualification exercised eight files including shared Connect storage with previous and current clients. Independent QA found both legacy trigger fixtures byte-identical after rejection. |
| 3. PostgreSQL installation and rotation | Met. [Qualification](../qa/persistence.md) records `durable: 892 distinct passing tests` and a previous-client receipt recovery. Coverage includes serialized reinstall, ordered checksums, unknown revisions, missing uniqueness, injected DDL rollback, grant boundaries and exact login refusal through driver cleanup. |
| 4. Recovery and verification | Met. The [operator guide](../persistence.md) covers backups, uncertain commits, rollback and stale writers. README and the Unreleased changelog describe the change. Central regression recorded `5462 passed, 7 skipped, 5 subtests passed in 347.58s (0:05:47)`. The report accounts for the transport and optional protobuf skips and records formatting, lint and type checks. |

## Gate disposition

The final [G4 review](persistence.md), independent QA and [security review](../qa/persistence-security.md) close the blocking findings through `506432a`. Only documentation changed afterward. The tree was clean before this report and `git diff --check 6cac064..6a44052` emitted no diagnostics. This audit uses the recorded runs. No open blocker, major, waiver or unrelated scope change found. The CI evidence changes enforce the planned database checks.

Qualification assumes private SQLite files and trusted PostgreSQL ownership. Current SQLite stores can admit triggers. PostgreSQL catalog checks do not certify every type, routine body or grant. The previous SQLite client was tested as a StateStore reader only after upgrade. Security records a pre-existing XML reader finding and requires current advisory checks before any external release.
