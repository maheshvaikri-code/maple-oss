# Phase 46 Workspace · G4 code review

**Pass after recheck at `e9653e62`** · Code Reviewer · 2026-12-29 · `30d59e23..876271d3`

Reviewed against the [brief](../briefs/workspace.md), [plan](../plans/workspace.md), [ADR 259](../adr/259-workspace.md) and [design standard](../../DESIGN.md). The initial review returned the build for correction. The recheck covers the conflict fix and its regression test.

## Findings

| Severity | Location | Finding | Resolution |
|---|---|---|---|
| MAJOR | apps/maple-workspace/workspace.js lines 99–100, 218, 252 | A stale submission loses the second author's local text. Readback replaces the editor value and deletes the local copy when the winning draft is pending. The author cannot recover it after rejection. | Fixed at `e9653e62`. The author can recover the divergent draft separately from the exact review text. Sign-out clears the copy. |

## Initial evidence at `876271d3`

With two author contexts on revision 1, B edited the reply to `My unsaved alternative.` and A submitted `Sent from A`. B submitted, waited for the revision conflict notice and inspected the reply. The reviewer rejected A's submission and B refreshed. Chrome returned these reply values in B.

```text
Conflict Sent from A
After rejection Sent from A
```

The server protected the submitted revision. The data loss occurred in the browser. Review covered role visibility, replay, atomic decisions, bounded storage, stream ordering, stale readback and logout. I inspected the existing mobile, light and dark draft and reviewer screenshots. The focused tests passed without exercising the divergent edit scenario.

```text
$ python -m tools.design_references
26 design references verified
$ pytest -o addopts= -q tests/test_workspace*.py
.................................................................        [100%]
65 passed in 0.24s
```

Pytest also warned about the unset asyncio fixture loop scope. The checkout lacked a local Playwright install. I ran the repository test in Chrome with its import redirected in memory to cached Playwright 1.61.1, matching the package pin.

```text
$ sed 's|from "playwright"|from "/tmp/maple45/node_modules/playwright/index.mjs"|' apps/maple-web/tests/workspace.mjs | node --input-type=module
Workspace passed: two roles, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, logout.
```

## Recheck at `e9653e62`

I reran the Chrome test using the same command and independently repeated the original conflict with B at 360 px. B retained its unsent edit in a separate field through rejection and refresh. The reviewer and A had no copy. Sign-out emptied B's field. No open findings remain.

```text
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, logout.
Conflict Sent from A | My unsaved alternative.
After rejection Sent from A | My unsaved alternative.
Isolated and cleared on logout.
```
