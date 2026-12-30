# Phase 47 Workspace code review

**G4 pass** · Code Reviewer · 2026-12-29 · `706b6dd8..d5ed767b`

Reviewed against the [brief](../briefs/workspace47.md), [plan](../plans/workspace47.md) and [ADR 260](../adr/260-workspace-durability.md). No blockers or major findings.

## Findings

| Severity | Location | Finding and recommendation | Status |
| --- | --- | --- | --- |
| Minor | docs/workspace.md line 15 | The walkthrough previously described a single retained edit. Step 3 now uses “Your unsent edits” and explains that distinct conflicting edits remain in the tab until reload or sign-out. | Fixed and verified at `8a97241f` |

Rechecked the guide against the label and the tab-local backup logic at the same commit.

```text
$ git show 8a97241f:apps/maple-workspace/index.html | grep 'Your unsent edits'
            <label for="unsent">Your unsent edits</label>
$ git show 8a97241f:apps/maple-workspace/workspace.js | grep -nE 'backups.clear|prior.includes'
93:    backups.clear();
245:          if (!prior.includes(edit.text)) backups.set(item.threadId, [edit.text, ...prior]);
```

## Scope and evidence

Changes stay within private Workspace tools, browser, tests and documentation. The lock covers revision checks and persistence. The write path syncs the file and directory before acknowledgment. Exact replay reconstructs the original answer while reviewer reads exclude history. The tests cover competing continuations, corruption, failed replacement, two process kills, rotated keys, stale decisions, receipt recovery, event order and aggregate counts. Browser review here covered the source diff and test assertions. Browser execution, screenshots and independent client verification belong to the separate integration checks.

`git diff --check 706b6dd8..d5ed767b` produced no output. Focused run with the local environment and repository on PYTHONPATH emitted the existing pytest-asyncio fixture loop scope warning and ended with

```text
$ pytest -o addopts= -q tests/test_workspace*.py
........................................................................ [ 80%]
..................                                                       [100%]
90 passed in 0.65s
```
