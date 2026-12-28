# Studio 28 code review

Code Reviewer · G4 · 2026-12-27
Reviewed [brief](../briefs/studio-28.md), [plan](../plans/studio-28.md) and [ADR 246](../adr/246-studio-28.md) against ccc40b1..fa8aded and the correction at 298580f.

## Findings

| Severity | Location | Finding and correction | Resolution |
|---|---|---|---|
| BLOCKER | tools/studio/builder.js:49–53 | Before validation the new review button passed undefined to the proposal parser. Disable the button initially and test that validation unlocks it and editing locks it again. | Fixed in 298580f. Reproduced and verified independently in Playwright. |
| MAJOR | tests/_studio_campaign.py:76 | The existing two-worker fixture failed during the integrated recheck before opening Studio. Ensure deterministic claims while retaining both workers and the four-case replay check. | Fixed in f87f2a7 and f40385f. |

## Scope and evidence

The server scopes revisions by workspace and checks the exact UUID and workflow before joining telemetry. Registries project approved metadata and the distributed host binding exposes status only. The disposable fixture serializes confirmed mutations under a version lock. The author sandbox validates the proposal again and hashes its serialized manifest. Draft and release-version edits invalidate prior results. No production deployment or public SDK change appeared in this diff.

The initial pytest run emitted warnings from the shared coverage database. I isolated the focused tests from coverage reporting. No coverage percentage is claimed.

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -q -o addopts= tests/test_studio_{extensions,distributed_connect,review}.py
.........                                                                [100%]
9 passed in 0.10s
$ MAPLE_STUDIO_SHOTS=$(mktemp -d) node apps/maple-web/tests/studio-governance.mjs
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
```

I inspected the first run's light and dark captures at 1440, 1280, 640 and 360 pixels. The initial browser suite missed the unvalidated Builder path. A direct Playwright mount of Builder with a JSON-parsing review callback produced these results before and after the fix.

```text
initially enabled true
"undefined" is not valid JSON

initially disabled true
validated ticket
disabled after edit true
```

The expanded governance run at 298580f stopped in lab setup.

```text
RuntimeError: Missing campaign case
```

The fixture now lets both workers finish a claim before polling an idle worker once. Repeated idle status fails and worker exceptions propagate. The real campaign still requires four results, both workers, the intentional mismatch and zero replayed entries. The screenshot-enabled governance suite passed at f87f2a7, including both themes at 200% CSS zoom. I inspected those captures. Final recheck at f40385f after extraction of the claim helper and deterministic idle and exception tests:

```text
$ python -m pytest -o addopts= -q tests/test_studio_campaign.py
..                                                                       [100%]
2 passed in 1.05s
$ node apps/maple-web/tests/studio-governance.mjs
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
$ git diff --check ccc40b1..f40385f
```

## Follow-up through da1050c

Reviewed f40385f..da1050c. Revoked authority now returns HTTP 403 before the lab callback can run. The new history test checks that a run outside the workspace never reaches the Observe ledger. The proposal dialog alone receives the viewport bounds and internal scrolling. The browser suite checks focused button position even when capture is off. I inspected ten proposal screenshots across both themes, desktop, mobile, short landscape and 200% CSS zoom. The focused Prepare proposal button remained visible. The operator guide and changelog now cover this feature.

The initial Python run skipped the two PostgreSQL cases until I enabled the disposable local database fixture. The complete run follows.

```text
$ MAPLE_TEST_POSTGRES=1 python -m pytest -o addopts= -q tests/test_management_studio.py tests/test_studio_history.py
...............                                                          [100%]
15 passed in 1.43s
$ MAPLE_STUDIO_SHOTS=$(mktemp -d) node apps/maple-web/tests/studio-governance.mjs
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
$ git diff --check f40385f..da1050c
```

## Verdict

**G4 pass through da1050c.** Both original findings resolved. No additional findings.
