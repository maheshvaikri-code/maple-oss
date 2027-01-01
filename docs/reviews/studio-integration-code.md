# Studio integration · G4 · 2027-01-01

**Code Reviewer · Pass for source integration** of `b32fb75f..ca035c2a`. No open blocker or major finding identified. Reviewed the 216-commit range by sampling shared boundaries alongside the existing slice reviews. This sign-off excludes deployment, hosted services and browser qualification.

Against the [operations brief](../briefs/production-operations.md) and [plan](../plans/production-operations.md), I checked dedicated Studio release sessions, managed identity checks, review-to-dispatch binding, guarded inventory and recovery, and the application workflow. The [Bot handoff correction](production-qualification.md) and [checkpoint null distinction](graph-recovery.md) are present in source. The [campaign pin caution](production-operations.md) remains relevant. Both decision makers should verify the same separately retained campaign pin. No dependency manifest change appeared in the range. The changelog is included.

## Local evidence

`git diff --check b32fb75f..ca035c2a` exited 0 without output. Pytest summary excerpts follow. Both runs emitted the pytest-asyncio fixture loop scope deprecation warning. The second run enabled the cold restore skipped by the first.

```sh
export PATH=/private/tmp/maple48/pg/bin:$PATH PYTHONPATH=/private/tmp/maple48/deps
.venv/bin/python -m pytest -o addopts= -q -rs tests/test_production_*.py tests/test_studio_{builder,fleet}_runtime.py tests/test_web_runtime_gate.py
SKIPPED [1] tests/test_production_recovery.py:33: opt in to isolated PostgreSQL cold restore
128 passed, 1 skipped in 23.89s

MAPLE_GRAPH_RESTORE=1 .venv/bin/python -m pytest -o addopts= -q -rs tests/test_production_recovery.py tests/test_agents_runtime.py tests/test_timeline_*.py tests/test_workflow_timeline.py
111 passed in 12.58s
```

## Follow-up · ef8dbbd6

**G4 pass.** Escape and Close both respect the busy guard and remove the comparison previews without changing the editable graph. The regression checks both dismissal paths, reopening and the remaining seven draft nodes. Local Chrome result from `PYTHON=.venv/bin/python node tests/designer/browser.mjs` follows.

```text
Designer browser walk passed
```

## Follow-up · f4548688

**G4 pass.** The disposable PostgreSQL job enables both graph restore tests before pytest and retains mandatory evidence validation. Local results follow. Hosted CI remains unverified here.

```sh
.venv/bin/python -m pytest -o addopts= -q tests/durable/test_assurance_gate.py
18 passed in 0.05s
PATH=/private/tmp/maple48/pg/bin:$PATH PYTHONPATH=/private/tmp/maple48/deps MAPLE_GRAPH_RESTORE=1 .venv/bin/python -m pytest -o addopts= -q tests/durable/test_graph_restore.py
2 passed in 2.92s
```

## Designer branding · 89a0095e..2313a932

**G4 pass.** All eight Designer SVG paths match Studio. I inspected the supplied light and dark captures at 390, 640, 1280 and 1440 pixels. The wordmark, charcoal header and red-orange save action remain visible at each width. The 640-pixel capture represents reduced available width. The separate Studio test changes match the current project loading and empty-state strings in `tools/studio/studio.js`. I checked those strings against source only.

```sh
.venv/bin/python -m tools.design_references
26 design references verified
PYTHON=.venv/bin/python node tests/designer/browser.mjs
Designer browser walk passed
```

## Storage refusal and graph HTTP boundary · 9c0047d6..42e2f02e

**G4 pass.** Exercises and Home check platform support before creating private storage. POSIX retains the real storage tests. The graph test accepts a 512 KiB request and checks rejection of larger declared lengths before sending the body, avoiding a race with the server closing the socket. Local POSIX results include simulated Windows refusal. Native Windows remains unverified here.

```sh
PATH=/private/tmp/maple48/pg/bin:$PATH PYTHONPATH=/private/tmp/maple48/deps .venv/bin/python -m pytest -o addopts= -q -rs $(git diff --name-only 9c0047d6..42e2f02e | grep '^tests/test_')
85 passed in 5.89s
```

## Fleet refresh · 767e8bd7

**G4 pass.** New run and worker buttons inherit the busy flag. The finally block queries the live controls and restores editing restrictions. The regression holds the detail request after snapshot rendering and checks the same run before and after release. I inspected eight supplied Chrome captures including mobile and zoom.

Local output from `tests/fleet.mjs` via the disposable Fleet trial, with WebKit run separately. The default Playwright cache lacked Firefox. The alternate Firefox installation stalled, leaving that engine unverified.

```text
chromium fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts
webkit fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts
```

## Graph lab approval consistency · 2d30339f

**G4 pass.** The overview sets repeatable read before the first query. A separate connection approves during the regression test. The original snapshot retains the pending state and matching decision ID, a duplicate approval fails, and the later completed view clears the ID. Author visibility remains unchanged.

```sh
PATH=/private/tmp/maple48/pg/bin:$PATH PYTHONPATH=/private/tmp/maple48/deps .venv/bin/python -m pytest -o addopts= -q -rs tests/test_graph_delivery_service.py
3 passed in 1.77s
```
