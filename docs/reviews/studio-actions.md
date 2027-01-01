# Studio actions code review

[ROLE: Code Reviewer] · G4 · 2026-12-31 · `6e4b2eb6..409d328e`

Reviewed against the [brief](../briefs/studio-actions.md), [Studio plan](../plans/studio-actions.md) and [lab controls plan](../plans/studio-lab-controls.md).

## Findings

**[MAJOR] Resolved — stale connector state after an unconfirmed change.** In `tools/studio/workbench.js:749–756`, the extra inspection panel clears only when a read begins. In `tools/studio/distributed.js:78–92`, a rejected change promise skips the read. The operator can therefore continue to inspect outdated binding and operation details after a successful write whose reply was lost. The corrected Workbench (commit `254fb156`, Git blob `2c403c4a`) clears both projections at confirmation. I reran the Chrome regression that drops the successful reply and checks the panel before and after explicit refresh.

Reproduced with the unified lab author on Secrets using Playwright to fetch and abort the first lab-connect response after Confirm revoke. Output excerpts follow in order, with the last excerpt after Retry refresh.

```text
200
```

```text
studio_lab.lookup
static
Verify custody with the host
Distributed Connect

Change unconfirmed. Refresh to check for newer state before trying again.
```

```text
studio_lab.lookup
missing
Binding missing
```

## Scope and evidence

Reviewed sidebar dispatch, scoped displays, task forms, command validation, author checks, feature enforcement, virtual placement, work accounting and recovery. Inspected light and dark Schedules captures at 1280, 1440, mobile and 200% zoom. No external provider or package was added. The review covers targeted checks. Full browser coverage belongs to G5.

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -q tests/test_studio_lab_controls.py
============================== 7 passed in 3.82s ===============================
$ cd apps/maple-web
$ node tests/studio-shell-actions.mjs
Single navigation, agent inspection, scoped run export, health checks, traces and mobile access passed.
$ node tests/studio-feature-actions.mjs
Studio feature controls passed · cancellation, three toggles, stale and lost responses, rediscovery, scope, roles and reflow
$ node tests/studio-control-actions.mjs
Studio lab control actions passed
$ node tests/studio-context-actions.mjs
Studio context passed · 10 destinations, scoped checks, retry, themes and reflow
$ node tests/studio-component-actions.mjs
Studio component actions passed
$ node tests/studio-workbench-actions.mjs
Workbench actions passed for queues, revisions, runtime, credentials, targets, installation, traces and recovery.
```

## Verdict

Pass after recheck. No open blockers or major findings.
