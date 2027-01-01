# Studio unification review at b64be075

Code Reviewer · G4 · 2026-12-31 · 7e9c7fd1..b64be075

Reviewed the [brief](../briefs/unification.md), [plan](../plans/unification.md) and [contract](../plans/unified-contract.md). The change targets the planned local directory, role projections, CLI and synthetic exercises. Checked command dispatch, authority, revision fencing, recovery and UI integration. Browser and PostgreSQL evidence remain with G5.

## Findings

**MAJOR · Resolved in working diff after b64be075 · tools/studio/ecosystem.js:329–355 and tools/studio/studio.js:279–310,952.** After a stale write or lost reply the form blocks submission and directs the operator to refresh. Refresh recreates the entire view and discards the selected component, action and unsent values. The browser test closes the stale page before trying recovery. Preserve the draft in memory within the same session and scope while refreshing the revision and evidence. Require explicit resubmission. Extend the stale test through Refresh and check that no command is automatically sent.

## Execution

```
python3 -m tools.design_references
26 design references verified
.venv/bin/python -m pytest -q tests/test_studio_{catalog,ecosystem,exercises,intelligence}.py
======================== 72 passed, 1 skipped in 4.39s =========================
which initdb
initdb not found
```

## Recovery recheck

The shell now refreshes the mounted directory. Discovery checks scope, restores the selected action and edited fields in memory and leaves submission to the operator. The stale regression checks Knowledge, the remember action, the note and the enabled submit button at revision 8. The working test also counts commands after an interrupted reply.

Reviewed the supplied Chrome logs from stalebug and staleverify. Relevant excerpts follow.

```
+ 'Agents SDK'
- 'Knowledge'
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, loading, failure recovery, themes and reflow
```

The supplied success log predates the explicit lost-reply check. Browser execution and screenshot inspection remain with G5.

## Verdict

G4 pass. The draft recovery finding is closed.
