# Studio 27 scope review

**G6 entry approved for local integration only.** Project Reviewer · 2026-12-27 · `6df69d4..1e80913`

The [brief](../briefs/studio-27.md) and [plan](../plans/studio-27.md) extend Studio 26 within the existing Workbench. The [operator guide](../studio-evidence.md), coverage records, README and Unreleased changelog describe that increment. No scope deviations or open major findings identified.

| Acceptance criterion | Evidence reviewed |
| --- | --- |
| Historical comparison | [QA](../qa/studio-27-independent.md) covers adjacent windows, precision, missing data, retention, groups and tenant isolation. |
| Installed operations | [Security](../qa/studio-27-security.md) verifies scoped, bounded metadata and redaction. QA exercised manager changes, search and absent bindings. Hosts must dedicate the manager and ledger to one workspace. |
| Evaluation work | Disposable PostgreSQL receipts show four cases across two local worker registrations. The intentional mismatch and replay with zero new outcomes distinguish execution from evaluation success. Both registrations share a process and login. |
| Visual authoring | QA covered author restrictions, editing, stale validation, failure recovery, cost simulation and export. [G4](studio-27.md) verified the repeat-selection draft fix at 1e80913. The delta since security review contains only selection guards and their regression test. |
| Isolation and usability | QA recorded directory denials, absent sources, keyboard operation, both themes, narrow layouts and zoom. [ADR 245](../adr/245-studio-27.md) limits the lab and private bindings. No production action, public contract, dependency or credential change identified. |

Observed excerpts from the full Python log and the browser log, with the Evidence line also present in the final browser rerun.

```text
6258 passed, 7 skipped, 5 subtests passed in 375.12s (0:06:15)
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
```

The skips concern NATS availability, transport security capabilities and absent protobuf. The release owner still needs to record the completed browser rerun, static checks and final repository state. This decision grants no merge, deployment or publication authority.
