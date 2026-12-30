# G4 code review · Time Travel · 30 December 2026

[ROLE: Code Reviewer] Class L · enterprise on · startup on · local preview

Reviewed c10b2f7c..cb329764 and follow-ups through e74333a1 against the [brief](../briefs/time-travel.md), [plan](../plans/time-travel.md) and [ADR 265](../adr/265-time-travel.md).

## Findings

| Severity | Location | Finding | Resolution |
|---|---|---|---|
| BLOCKER | tools/studio/travel.js:293 at cb329764 | Replay compared serialized JSON. PostgreSQL reordered object fields, making equivalent newly simulated frames appear stale. The original lost-response test read a saved branch on retry and missed this path. | Fixed at e74333a1. Structural equality ignores object field order and retains value types and array order. Playwright covers immediate replay and rejects a changed nested price. |

A separate Chrome probe selected Speed at Offers, created the branch and clicked Replay checkpoint immediately. Before the fix the notice read

```text
History is stale or the request conflicts. Refresh history and check the branch limit.
```

After the fix the same probe returned

```text
Draft replayed from saved evidence.
```

## Evidence

Local commands and result lines

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -q -o addopts= tests/test_time_travel.py tests/test_travel_store.py tests/test_travel_scenario.py tests/test_gate_workflows.py
..............................................                           [100%]
46 passed in 9.85s
$ node apps/maple-web/tests/time-travel.mjs
Time Travel · login, replay, stale recovery, exact retry, nested comparison, layouts and logout passed
```

Pytest also issued a pytest-asyncio deprecation warning for an unset default fixture loop scope. The design verification preceded the correction. Inspected light and dark Studio captures for original and comparison views at 1440, 1280, 640, 390, 320 and 200% CSS zoom. The correction changes evidence comparison only. Chrome rechecked keyboard navigation, reduced motion, recovery and palette assertions.

## Scope check

The native adapter checks the completed workflow, task generations and independent review before capture. Journal reads validate stored evidence without stepping the workflow. Tenant locks serialize request reuse and enforce the 32-branch limit. The suffix uses only fixed local operations. Observe distinguishes simulated totals from new work. The listener scopes the tenant and restricts assets and actions. Tests include worker loss, a fresh interpreter, retries, corruption and cross-tenant attempts. The guide and changelog describe the disposable lab. No change to the browser SDK or existing durable schema.

## Verdict

Pass G4 for the synthetic local preview through e74333a1. No open findings. G5 review remains separate. Hosted CI, remote deployments, live models and external effects were outside this review.
