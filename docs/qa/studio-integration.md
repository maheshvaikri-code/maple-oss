# Studio integration G5 QA decision

**PASS for local source integration** · QA Engineer · 2027-01-01
Base `b32fb75f` · tested source `ca035c2ae6da9f948ed3e543cab7f3641be2aebf`

## Independent regression

On macOS with Python 3.12.16, 215 distinct tests passed across two selections. The first shell lacked initdb on PATH. I included all nine skipped cases in the second run with PostgreSQL 17.12 on PATH. The local wrapper used tests.test_studio_shared.cluster to start a disposable socket-only database and ran pytest with `-o addopts= -q -rs`. Both runs warned about the unset pytest-asyncio fixture loop scope.

```text
$ .venv/bin/python -m pytest -o addopts= -q -rs tests/test_studio_{builder_state,projects,ecosystem,graph_engine,workflow_plan}.py tests/test_workflow_migrate.py tests/test_timeline_{engine,store}.py
156 passed, 9 skipped in 1.03s
$ python /tmp/maple-production-qa/run.py tests/test_timeline_store.py tests/test_production_{health,rollout,admin,provider,evidence,studio,gate}.py
59 passed in 14.02s
$ .venv/bin/python -m tools.production_health --manifest /nonexistent/pins.json invoice@r1
Check manifest, observer grant and authority installation. See docs/production-health.md.
{"alerts": ["HEALTH_UNKNOWN"]}
$ echo exit $?
exit 2
```

The first selection checked Studio state, projects, graph and workflow planning, migration and timeline behavior. The second covered concurrent journal reservations and reopening, campaign validation, onboarding collisions, signed quality evidence, promotion order, provider limits, grant revocation during mutation and expired sessions. Missing health evidence returned an actionable failure. No blocking defect reproduced.

## Evidence and limits

The [operations brief](../briefs/production-operations.md) and [plan](../plans/production-operations.md) map to [six independent checks](production-operations-independent.md) and [broader regression and Chrome evidence](production-operations.md). I also reviewed the filed [graph](graph-advanced.md), [restart](graph-restart.md) and [application qualification](production-qualification.md) results. The [Harness disclosure veto](agent-harness-security.md) records a superseding recheck at b8eb8875. Security votes separately.

Hosted checks remain required before merge. [Firefox comparison and Fleet qualification](web-enterprise.md) remain open before release. This spot check did not rerun browsers, the complete repository suite, external integrations or production soak.

## Council follow-up · ef8dbbd6

**PASS for source integration.** The repository Playwright walk in Chrome verified that Escape and Close each remove both comparison canvases and leave seven draft nodes after dismissal. Review covered only this change. The hosted and release gates above still apply.

```text
$ source .venv/bin/activate; node tests/designer/browser.mjs
Designer browser walk passed
```

## Council follow-up · f4548688

**PASS for source integration.** The disposable PostgreSQL job now enables graph restore before pytest and retains the required evidence check. Both cold restore and registered Designer restart ran locally with the assurance tests and no skips. Hosted CI remains a separate gate.

```text
$ MAPLE_GRAPH_RESTORE=1 python /tmp/maple-production-qa/run.py tests/durable/test_assurance_gate.py tests/durable/test_graph_restore.py
20 passed in 2.53s
```

## Council follow-up · 89a0095e..2313a932

**PASS for source integration.** I ran the Designer Chrome walk and inspected all eight supplied light and dark captures at 390, 640, 1280 and 1440 CSS pixels. The red knot and lowercase white wordmark remain visible on charcoal. Both themes retain the red-orange Save version action. The 640-pixel capture checks reflow, not actual browser zoom. The supplied Management Studio run passed with the updated project loading and empty-state assertions. Hosted checks remain separate.

```text
$ .venv/bin/python -m tools.design_references
26 design references verified
$ source .venv/bin/activate; node tests/designer/browser.mjs
Designer browser walk passed
```

## Council follow-up · 9c0047d6..42e2f02e

**PASS for local source integration.** I ran all nine changed test modules on macOS with disposable PostgreSQL. Simulated Windows exercise storage and both workflow home modes refused access before creating files. Hosted Windows must still verify native behavior. A separate loopback Graph Designer probe sent valid padded list requests up to the limit and only headers above it. The server rejected the excess length without waiting for a body.

```text
$ python /tmp/maple-production-qa/run.py $(git diff --name-only 9c0047d6..42e2f02e | grep '^tests/test_')
85 passed in 5.78s

524287 200
524288 200
524289 400
```

## Council follow-up · 767e8bd7

**PASS for local source integration.** The supplied pre-fix Fleet assertion observed `false !== true` at the delayed detail check. After adding the existing PostgreSQL driver directory to PYTHONPATH, I ran the Chrome walk against an isolated Fleet lab. The replacement run button stayed disabled while the test held the detail response and became enabled on completion. I checked the supplied desktop approval and mobile dark captures. WebKit passed per the integration run. Firefox still requires hosted Linux verification.

```text
$ python /tmp/maple289/chrome.py
chromium fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts
```

## Council follow-up · 2d30339f

**PASS for local source integration.** The PostgreSQL regression committed approval on another connection during an overview read. That overview retained the original pending decision ID and awaiting-approval state together. Replaying the decision failed, and the completed run showed events with no pending ID. Hosted checks remain separate.

```text
$ python /tmp/maple-production-qa/run.py tests/test_graph_delivery_service.py tests/test_studio_graph_delivery.py tests/test_graph_operations.py
6 passed in 8.54s
```
