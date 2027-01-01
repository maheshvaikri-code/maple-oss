# Managed agents independent G5 QA

QA Engineer · 2026-12-31 · c681ef1e..0a71cec6 · Darwin, Python 3.12.16, Chrome and repository Playwright, disposable local lab only.

**Pass for the focused candidate checks.** No blocking defect reproduced. Security sign-off and repository-wide regression results are separate. No external provider, PostgreSQL script, screen reader or production target was exercised.

| Brief | Executed checks | Outcome |
|---|---|---|
| 1 | Chrome author flow plus independent history and archive tests | Cloning preserved isolation. Version selection and restoration appended a copy. Running deployments retained the old revision. |
| 2 | Runtime profiles, inventory, memory, citation, refusal and malformed input tests | Passed, including charged failures and isolated replica histories. |
| 3 | HTTP authority and shared budget, review invalidation, rollback and capacity tests | Concurrent creates produced 200 and 409. Wrong role and cross-scope requests failed. Reviewer evidence excluded raw output. |
| 4 | Chrome promotion, invocation, scale and restart plus pinned release tests | Two invocations reached instances 1 and 2. Stopped invocation and excess scale were denied. |
| 5 | Managed and shared Agents browser scenarios | Enter opened the form, Escape dismissed the inspector, lost replies recovered by refresh. Registry and legacy draft operations passed. |

Inspected 24 viewport captures of configuration, pending decision and deployed agent in both themes at 1440, 1280, 390 and 1280 with 200% CSS zoom. Visible focus and state labels remained distinct. At high zoom the first viewport primarily shows the header. Automated overflow checks passed with reduced motion. Keyboard coverage was partial.

## Execution evidence

`python -m tools.design_references` and `python -m pytest -q tests/test_studio_{fleet_http,fleet_runtime,managed_fleet}.py`

```text
26 design references verified
============================== 34 passed in 4.10s ==============================
```

`node apps/maple-web/tests/studio-build-agents.mjs` and `node apps/maple-web/tests/studio-managed-agents.mjs` (managed scenario also passed separately with MAPLE_FLEET_SHOTS enabled).

```text
Agents passed · draft, failed and passing evaluation, stage, verify, revert, conflict, lost reply, reviewer, registry and reflow
Managed agents passed · create, test, stage, independent review, promotion, execution, stop/start/restart, immutable revision, restore, clone, archive, role boundaries and reflow
```

Additional direct checks used the test catalog and runtime with ASCII inputs and one prompt placeholder. Alternating archive and unarchive after creation produced the last three rows below, showing revision, journal length, audit length and archived flag.

```text
name 63 accepted
name 64 accepted
name 65 rejected
prompt 255 accepted
prompt 256 accepted
prompt 257 rejected
topic 127 accepted
topic 128 accepted
topic 129 rejected
255 255 32 False
256 256 32 True
257 256 32 False
```
