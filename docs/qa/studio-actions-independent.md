# Independent Studio verification

QA Engineer · G5 · 6e4b2eb6..409d328e · Local synthetic fixtures and Chrome

**Targeted QA passed.** Security sign-off and the broader regression run are separate. The 59-page checks verify routing in both roles. The action suites exercise representative workflows, without claiming every permutation on every page.

## Execution

Ran `python -m tools.design_references`, `python -m pytest -q tests/test_studio_{lab_controls,ecosystem}.py` and, from apps/maple-web, Node on tests/studio-navigation.mjs and the six studio-*-actions.mjs files. Selected output follows.

```text
26 design references verified
============================== 13 passed in 6.44s ==============================
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
Studio context passed · 10 destinations, scoped checks, retry, themes and reflow
Studio component actions passed
Studio lab control actions passed
Studio feature controls passed · cancellation, three toggles, stale and lost responses, rediscovery, scope, roles and reflow
Single navigation, agent inspection, scoped run export, health checks, traces and mobile access passed.
Workbench actions passed for queues, revisions, runtime, credentials, targets, installation, traces and recovery.
```

## Edges and limits

The Python suites exercised malformed and extra fields, stale revisions, reviewer refusal, paused and exhausted budgets, unavailable hosts, feature gating and rollback. Chrome exercised disabled controls, keyboard navigation, collapsed groups, lost replies and explicit refresh. Inspected Schedules captures in both themes at 1280, 1440, 390 and 1280 with 200% CSS zoom. A repeated strip appeared at the bottom of the light captures. A separate DOM check returned `[ 940, 940, 'NAV', 'HEADER' ]` for viewport height, document height and matching elements. No duplicate navigation in the DOM. No screen reader pass.

Direct Lab submissions with ASCII questions of 511, 512 and 513 bytes accepted the first two for Bot and rejected the third. Workspace rejected all three. Its existing handler additionally caps trimmed questions at 500 characters, as noted by the UI. Keep that qualification in operator guidance. Pytest emitted the existing asyncio fixture loop scope deprecation warning.
