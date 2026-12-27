# Phase 12 • Frozen contracts

Read DESIGN.md and its installed Markdown references. Use existing Playwright
under apps/maple-web and system Chrome. Shared verification matrix in brief.
Keep each worker's browser evidence under its own subfolder of
/tmp/maple-run.MeifEynf/p12. Do not commit screenshots of real identities.

1. MAPLE Web worker owns apps/maple-web/public/*.css, networks/*.css,
   extension/popup.css and corresponding HTML only where needed. Improve
   design across supplier, enterprise, platform, Observe, widget, networks,
   live and extension surfaces. Add apps/maple-web/tests/design-web.mjs.
   No change to privileges, origins, extension permissions or existing tests.
2. Python UI worker owns maple/designer/static/*.css and index.html,
   maple/observe/dashboard.py, maple/operations/report.py,
   maple/connect/console_ui.py, maple/connect/admin_dashboard.py and their
   associated private CSS source if needed. Preserve CSP and offline behavior.
   Add apps/maple-web/tests/design-core.mjs and optional tools/design_samples.py.
   No API changes. Verify in browser. Both UI workers cover criteria 1 and 4.
3. Data worker owns tools/_studio_data.py and tests/durable/test_studio_data.py.
   Implement StudioData(*, tenant: str, workspace: str, operator: Database,
   reporting: Database, runtime: Database, role: str) for roles author, reviewer.
   No HTTP. Methods snapshot() returns JSON dict keys tenant, workspace, role,
   version, grants, rules (asdict Phase 9), agents (list of {id,capabilities:
   list[str],active:bool}), runs (list of {id,workflow,state,created:ISO str,
   tasks:list[{name,stage:int,state,agent:str|null}]}), nodes (Phase 10 report),
   changes (list of {id,author,base:int,status} unexpired). Limit lists and
   filter exact workspace and tenant. reporting trusted read-only in tenant
   database, runtime read-only in separate durable database. Use operator
   PolicyChanges for current and actions. inspect(change:str) -> dict exactly
   like console inspect. propose(draft:dict) -> str ID strict snapshot validation.
   decide(change:str, *,approve:bool, confirmation:str) -> None pins confirmation.
   Use existing Phase 11 APIs and validate in memory. No schema edits.
   Tests real isolated databases. Cover criteria 2,3,5.
4. Integrator owns tools/management_studio.py, tools/studio/*, integration
   fixtures, Playwright checks, CI and documentation. No new public APIs.
   Rollback by stopping the launcher and using the existing operator console.
