# Workspace 49 code review · fea7e6c8..8bb8d9df

Code Reviewer · 29 December 2026 · [Brief](../briefs/workspace49.md) · [Plan](../plans/workspace49.md) · [ADR 262](../adr/262-workspace-enterprise.md)

## G4 verdict · 30 December 2026

**Pass at 8bb8d9df.** All three findings closed. Studio refresh now uses the snapshot route for both readers and writers (22ae287c). The browser reconciles inactive edits against incoming revisions, preserves superseded text separately and restores selected files from independent File objects (cf43023c). The new uncertain-response test checks that refresh finds committed work without duplicating a thread. Also reviewed session rechecks (3d57d508) and database binding of login mode and account assignments (8bb8d9df).

I reran the targeted suite and the repository Chrome test on the integrated candidate. I inspected mobile screenshots of Workspace and the budget page. The separate two-gateway probe below reads the restored file contents and submits revision 2. Its pending draft now matches the new answer.

```text
$ python -m pytest -o addopts= -q tests/test_workspace_{agents,identity,enterprise}.py
26 passed in 4.55s
$ node apps/maple-web/tests/workspace-enterprise.mjs
Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.
```

```text
/api/snapshot 200
/api/snapshot 200
attachment after navigating Sample
attachment after refresh Sample
How long? You can return unused items within 30 days of delivery. Open your order and select Start a return. Revision 2 true
Pending review You can return unused items within 30 days of delivery. Open your order and select Start a return.
```

## Initial review · b250b192

Return to G3. The candidate allows a stale edit to move to review against a different question. The shared Studio refresh handler also regresses existing reader mode.

| Severity | Location in b250b192 | Reproduction and impact | Correction |
|---|---|---|---|
| Blocker | apps/maple-workspace/enterprise.js lines 87, 160–174 and 235 | Alice edits a draft, clicks New and waits while Bob adds a follow-up on another gateway. After the list updates, Alice selects the changed thread. The form combines her previous answer with Bob’s new question and revision. Submit succeeds. | Reconcile all cached edits on every poll. Preserve mismatched text as a backup and display the latest answer. Test an unselected thread across gateways. |
| Blocker | tools/studio/team.js line 163 | Refresh passes a click event as the budget change. Reader refresh signs the reader out. A budget administrator cannot recover after a conflict. | Invoke refresh with no argument. Cover both reader refresh and recovery after a stale write. Verified the local handler correction below. |
| Major | apps/maple-workspace/enterprise.js lines 120–123 and 140 | Choose a text file on an existing draft, click New and return to that draft. Clearing the input also empties its saved live FileList. A follow-up can run without its intended document. | Save the File independently and restore it using DataTransfer. Check file contents after navigation and refresh. |

## Checks

Reviewed session binding and logout, tenant and role dispatch, specialist routing, grounding, lease fencing, replay, policy revision checks, SDK state projection, browser polling and Studio controls. The implementation follows the intended lab boundaries. Launch documentation and changelog were outside the reviewed commit range.

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -o addopts= -q tests/test_workspace_{agents,identity,enterprise}.py
26 passed in 4.39s
```

An independent Chrome probe used the repository Playwright helper and two synthetic gateways. The fields on the third line are the displayed question, draft, revision and submit-enabled flag.

```text
/api/budget 403
/api/budget 400
How long? Edited for first question Revision 2 true
Pending review Edited for first question
```

Second probe with the local Studio correction and a text attachment during navigation.

```text
/api/snapshot 200
/api/snapshot 200
attachment after navigating 0
How long? Edited for first question Revision 2 true
Pending review Edited for first question
```
