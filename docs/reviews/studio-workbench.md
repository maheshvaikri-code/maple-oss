# G4 review of Studio Workbench

Independent Code Reviewer · 27 December 2026 · `8bdcae3..f24bedc` · [Brief](../briefs/studio-workbench.md) · [Plan](../plans/studio-workbench.md)

## Findings

| Severity | Location | Observation and remedy | Status |
| --- | --- | --- | --- |
| Major | tools/studio/studio.js lines 175–176 and tools/studio/workbench.js lines 164–172 | A mistyped secondary approval key signs the reviewer out of Studio. The global 403 handler reloads before the approval error can be read. Distinguish secondary refusal from expired session authorization, preserve the valid session, clear the key, explain the refusal and exercise a correction in Chrome. | Fixed in `5ea5299` |
| Minor | tools/studio/studio.js lines 290–294 and tools/studio/workbench.js line 124 | Refresh in Awaiting approval or Uncertain effects switches to All runs. Preserve the selected queue when refreshing its first page and test both filters. | Fixed in `5ea5299` |

## Independent evidence

`python -m tools.design_references`

```text
26 design references verified
```

The initial focused pytest run skipped two history cases without the PostgreSQL opt-in. Rechecked the complete set with local PostgreSQL enabled.

`MAPLE_TEST_POSTGRES=1 python -m pytest -q -o addopts= tests/test_studio_{approval,history,sandbox,telemetry,workbench}.py`

```text
....................................................                     [100%]
52 passed in 2.21s
```

`node apps/maple-web/tests/studio-workbench.mjs` with temporary screenshot output

```text
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
```

An additional Playwright probe signed into the disposable reviewer, selected Awaiting approval, refreshed, selected the pending run again and entered an incorrect secondary key through the UI.

```text
Queue after refresh All runs
Secondary key HTTP 403
Login screen visible true
```

## Scope and verdict

Checked workspace predicates and cursor order, restricted event columns, separation of the disposable workflow principal, stale revision rejection, bounded graph and evaluation fixtures, telemetry coverage and unknown charges, Connect metadata, local Web report parsing and pinned manifest comparison. Inspected light and dark mailbox and uncertain queue captures at 1440, 1280, 640 and 390 CSS pixels plus the evaluation view. The 640-pixel view approximates reflow at double zoom. The browser test uses reduced motion and keyboard navigation.

## Verification of 5ea5299

The correction marks secondary credential rejection only after session authorization. The ordinary 403 path still clears expired sessions. I reran the original probe, adding a second queue check.

```text
Queue after refresh Awaiting approval
Secondary key HTTP 403
Login screen visible false
Queue after refresh Uncertain effects
```

Reran `node apps/maple-web/tests/studio-workbench.mjs` including the new wrong-key, refresh and corrected-key regression.

```text
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
```

**G4 passed.** Both findings closed. Proceed to independent G5 checks.
