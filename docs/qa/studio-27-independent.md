# Studio 27 independent QA

G5 · QA Engineer · 2026-12-27 · macOS, Python 3.12.16, Chrome and repository Playwright

**Pass for the focused Studio scope.** Tested 7b8b89c against 6df69d4 and checked that 9884ad8 changed only documentation and screenshots. No blocking defects found. Security and full repository checks belong to the separate gate reports.

## Executed checks

- Comparison tests covered window boundaries, precision, zero, empty and partial coverage, grouping and tenant isolation. Installed tests exercised manager state, scope and redaction. The campaign check verified worker receipts against disposable PostgreSQL, including the intentional evaluation mismatch.
- The browser drill exercised role restrictions, request scope rejection, operation search, comparison totals, campaign revisions, keyboard actions, stale validation, failed validation and retry, export, undo and zero and three unit simulations. It checked for external requests and browser storage. I inspected a contact sheet of 25 screenshots including both themes at 390, 1280 and 1440 pixels, 200% CSS zoom at 1280, and the dark builder. No obvious clipping of active tools or overlapping panels.
- With the default disposable lab and the drill's authenticated POST helper, I checked null JSON and the visible message for every absent source. With the directory lab's MFA login, I checked that the administrator had no Workbench button and each evidence route rejected an empty POST.

## Output excerpts

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -q tests/test_studio_{campaign,comparison,connect,workbench,sandbox}.py tests/test_management_studio.py
============================== 48 passed in 5.45s ==============================
$ python -m pytest -q --no-cov tests/test_studio_directory.py tests/test_studio_campaign.py tests/test_studio_connect.py tests/test_studio_comparison.py
============================== 15 passed in 1.21s ==============================
$ node apps/maple-web/tests/studio-evidence.mjs
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
```

Additional in-memory Playwright probes using the evidence and directory launchers produced these results.

```text
author Comparison 200 Observe is not connected
author Installed 200 No connector manager configured
author Campaign 200 No campaign attached
reviewer Comparison 200 Observe is not connected
reviewer Installed 200 No connector manager configured
reviewer Campaign 200 No campaign attached
administrator installed 400
administrator comparison 400
administrator campaign 400
```

The Python runs emitted a pytest-asyncio deprecation warning for the unset default fixture loop scope. The second run repeats three modules from the first.
