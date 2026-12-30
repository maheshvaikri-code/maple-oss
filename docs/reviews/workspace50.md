# Workspace 50 code review at f1f23fc6

Code Reviewer · G4 · 2026-12-30 · Class L · Enterprise and startup profiles

Reviewed 1dc8cebc..f1f23fc6 against the [brief](../briefs/workspace50.md), [plan](../plans/workspace50.md) and [ADR 263](../adr/263-workspace-runtime.md).

## Findings

| Severity | Location | Effect and recommendation | Resolution |
| --- | --- | --- | --- |
| Minor | apps/maple-workspace/enterprise.js 40–55, 352–379 | A saved replay can emit only the complete frame. The UI resets all stages to Waiting before dispatch, then keeps that display when the selected run matches shownRun. Show completed stages for the saved item when the trace is empty. Test a replay after another gateway commits the request. | Fixed in 91fdf3ae |
| Minor | apps/maple-workspace/enterprise.js 307–318 | Polling can change runtime.pending while the selected revision stays the same. The resume banner updates but Ask retains its previous disabled state until a refresh or selection change. Run controls after updating state in that branch and test both transitions across tabs. Server admission still protects the reservation. | Fixed in 91fdf3ae |
| Minor | apps/maple-workspace/enterprise.css 96 | The original green status rule included No match, Draft and running activity. The revised selector applies only to completed status and receipts. | Fixed in f1f23fc6 |

## Verification

Local PostgreSQL, disposable synthetic inputs and simulated model responses only. The Python results are from 14591566. Follow-up changes cover browser code, browser tests and documentation. I reran the browser checks at f1f23fc6.

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -o addopts= -q tests/test_workspace_{runtime,engine,nodes}.py
21 passed in 13.76s
$ node apps/maple-web/tests/workspace-runtime.mjs
Runtime passed: three streamed worker stages, exact review, SDK 1.0.0, replay, abort, truncated and invalid frames, themes, zoom and logout.
```

I inspected the light and dark Playwright captures at 1440, 1280, 640 and 360 pixels. The stage labels, conversation and review controls fit their columns in the recorded success state. The updated browser test injects a stale peer snapshot, confirms polling disables Ask, resumes an already saved request and checks the completed indicators. It checks the primary action against #ff4a26 with #141415 text in both themes and verifies theme persistence after reload. The regression test compares computed Draft and activity colors against the completed router in both themes. I checked the selector for No match separately in the CSS. The SDK remains unpublished at 1.0.0.

## Scope and verdict

G4 passes. All three minor findings are resolved. The changes keep the durable core untouched, bind the pinned model to worker selection, preserve a pending reservation through a gateway timeout, fence final writes by lease and constrain progress to allowlisted fields. Tests cover interrupted pure work, uncertain model outcomes, identity conflicts, tenant isolation and exact review. I reviewed the operator guide, SDK contract, README and changelog added or updated in 3f01c389. They explain recovery, blocked terminal outcomes, retention, rollback and simulated qualification. This review makes no live inference or deployment claim.
