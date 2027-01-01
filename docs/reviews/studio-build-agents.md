# G4 review of Build → Agents

Code Reviewer · 2026-12-31 · [Plan](../plans/studio-build-agents.md)

Reviewed `f7ea4216..563130ea` and the local refresh corrections. Compared the controls with the ecosystem work budget, staging flag, evaluation, revision and rollback logic. The write path stays inside the author lab. The registration snapshot supplies lease and run counts separately. Checked light and dark Chrome captures of the draft, confirmation and staged views across 1280, 1440, 390 and 200% zoom.

## Findings

| Severity | Location | Finding and correction | Status |
| --- | --- | --- | --- |
| Major | studio.js, refresh and pollPaused | Author polling stopped lease updates. A pending snapshot could also replace edits. Preserve the same-scope panel and focus across polls and lock the view during manual refresh. | Fixed locally. The new poll test changes and restores registry order while editing. |
| Major | studio.js, retry | Retry after a failed poll can bypass the refresh button's edit guard. Share the guard with Retry. | Fixed locally in refresh. The 503 regression test verifies the unsaved name survives Retry. |

## Evidence

The intermediate polling test reversed rows and failed its later registry comparison. The corrected test restores server order before comparison. Local run after that correction

```text
$ python3 -m tools.design_references
26 design references verified
$ PATH="/tmp/maple48/pg/bin:$PATH" PYTHON=/tmp/maple48/labenv/bin/python node apps/maple-web/tests/studio-build-agents.mjs
Agents passed · draft, failed and passing evaluation, stage, verify, revert, conflict, lost reply, reviewer, registry and reflow
```

## Verdict

Pass. Both major findings resolved and the Chrome suite rerun with the Retry regression.
