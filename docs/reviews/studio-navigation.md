# Code review of Studio navigation

Code Reviewer · 2026-12-31 · G4 · [Plan](../plans/studio-navigation.md)

Reviewed the local Studio diff against `848702a3` and the new Playwright test. Checked route selection, shortcuts, role-specific workbench and component actions, missing components, refresh handling and responsive navigation. Inspected light desktop and dark mobile captures of Agent Playground.

## Findings

| Severity | Location | Finding and resolution |
| --- | --- | --- |
| Major, resolved | tools/studio/studio.js, submit handler | Successful policy submission from the tree changed the view to Review inbox while retaining the Access Policies or Guardrails route. The handler now selects Human Approvals for tree submissions. The new regression submits a draft and checks the heading, breadcrumb and selected link. |

## Execution evidence

The first browser launch lacked `initdb` on PATH. Rechecked with the local lab environment and PostgreSQL binaries on PATH. The browser output below is from the rerun after the fix. The missing-component case also verifies that a removed Knowledge component cannot surface another component's form.

```text
$ python3 -m tools.design_references
26 design references verified
$ .venv/bin/python -m pytest tests/test_studio_catalog.py -q
============================== 22 passed in 4.62s ==============================
$ node apps/maple-web/tests/studio-navigation.mjs
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
```

## Verdict

G4 pass. No open major findings or blockers. The change stays within the Studio client and its tests. G5 covers independent verification.
