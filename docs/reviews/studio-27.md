# Studio 27 code review

Code Reviewer · 2026-12-27 · G4 · [Brief](../briefs/studio-27.md) and [plan](../plans/studio-27.md)

Reviewed the changes from 6df69d4 through 9884ad8. The evidence routes require StudioData, reject caller-selected scope and keep the disposable campaign separate from server actions. Checked adjacent time boundaries, retained coverage, integer precision, connector field allowlist, campaign receipts and replay, author gating, sandbox validation, stale replies, keyboard paths and export. Inspected the Playwright light and dark captures at 1280, 1440, 390 and 200% zoom for the evidence views and the Builder preview. The operator guide documents host trust, lab scope and ephemeral drafts. No public API or dependency changes found.

## Finding

**[MAJOR]** `tools/studio/workbench.js:80–86` remounted the active Builder on repeat selection. Pressing Enter on that button silently discarded all unexported edits without navigating away. Keep the existing Builder mounted for a repeat selection and cover the draft with a regression test.

Independent Chrome reproduction with the local Workbench module, an author and a renamed first step yielded

```text
Before: draft
After: classify
```

## Executed

```text
$ python -m tools.design_references
26 design references verified
$ pytest -q tests/test_studio_{comparison,campaign,connect}.py
============================== 7 passed in 4.15s ===============================
$ cd apps/maple-web && node tests/studio-evidence.mjs
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
```

Initial verdict — return to build for the repeat selection defect.

## Recheck and sign-off

Resolved at 1e80913. The repeat selection guards preserve the existing draft. The Playwright regression checks the step count after reselecting Builder and the edited step value after reselecting Workbench. Re-ran the integrated test with the fix in place.

```text
$ cd apps/maple-web && node tests/studio-evidence.mjs
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
```

**G4 pass at 1e80913.** No outstanding findings. Signed by Code Reviewer.
