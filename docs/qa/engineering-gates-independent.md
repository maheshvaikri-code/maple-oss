# Independent QA for engineering gates

**G5 verdict at 98dc3c5 — FAIL, return to G3.** Local macOS verification on 2026-12-26 against the Phase 1 brief, base 655a67f. Python 3.12 with PYTHONPATH set to the checkout, PostgreSQL 17.12 and Node v24.24.0. Security has a separate report.

## Blocking findings

1. Durable CI runs tests that still expect the old XML path and two inline Python steps. Preserve the coverage and failure checks when updating the workflow regression tests. The exact command and excerpts follow.

```text
python -m pytest -o addopts= -q tests/test_{engineering_evidence,quickstart_languages,durable_workflow}.py
>       assert "--junitxml=durable.xml" in script
>       assert guard["shell"] == "python"
E       KeyError: 'shell'
6 failed, 28 passed in 1.77s
```

2. The application checker accepts contradictory counts. In tests/test_engineering_evidence.py use root = _report(), set root.set("tests", "0"), serialize it and invoke _run("applications", path). Expected rejection. Actual exit code and stdout follow.

```text
testsuites tests=0 0 applications: 8 distinct passing tests
```

## Other acceptance evidence

- AC1. The focused run above exercised missing reports, malformed XML, skips, errors, failures, misleading names and a real pytest report. Padded valid XML gave these byte lengths and process exit codes.

```text
16777215 0
16777216 0
16777217 1
```

- AC2. Ran bash tests/durable/qualify_upgrade.sh, then tests/durable/test_guarded.py and tests/durable/test_guard_processes.py on a separate socket-only cluster. Both servers stopped. The drill retained its private lab by design.

```text
Baseline queued legacy work without guarded tables
Repeated install, paused, approved, dispatched once and retired plan
Previous client recovered identical receipt and completed pending work
Guarded status unchanged after rollback and new admission refused
17 passed in 2.65s
```

- AC3. Ran the six application modules from tools/check_applications.sh, including local HITL, and checked their fresh XML. Ran node --test tests/designer/canvas.test.mjs and both browser.mjs walks with existing Web build assets.

```text
95 passed in 1.84s
applications: 95 distinct passing tests
ℹ pass 5
ℹ fail 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
Designer browser walk passed
```

- AC4. Ran the quick-start parity test, checked linked files and target headings from the candidate, and ran python -m maple.cli doctor --json. The control guide lists owners, branch requirements, exceptions and remaining work.

```text
Quick-start, HITL and controls link checks passed
{"checks": {"core": true, "evaluation": true, "events": true, "execution": true, "interop": true, "retrieval": true, "server": true, "sessions": true}, "network": false, "ready": true, "status": "SUCCESS", "version": "2.2.0"}
```

This pass did not independently run a clean npm install, an installed Bot outside the checkout, PowerShell, the full suite or hosted workflows. The supplied Python environment lacked the maple-bot executable. Recheck the corrected candidate before sign-off.

## Final independent recheck at b961c1b

**PASS for the scoped local QA checks.** Both findings closed. The workflow retains the previous guards, adds a pre-existing file and symlink check and runs the stricter validator. Repeated the original three-file command and the contradictory XML probe. Also ran tests/test_gate_workflows.py alongside the six application modules.

```text
39 passed in 1.74s
testsuites tests=0 1 Invalid applications evidence: unexpected pytest summary attributes
97 passed in 1.98s
applications: 97 distinct passing tests
```

Ran all 15 required durable modules against a fresh socket-only PostgreSQL 17.12 cluster and checked the actual report with the revised validator. The drill and runtime sources were unchanged from the first pass.

```text
184 passed in 4.83s
durable: 184 distinct passing tests
waiting for server to shut down.... done
server stopped
```

Ran bash tools/check_applications.sh from a clean git archive of b961c1b. Used the local npm cache in offline mode and the installed Bot from the candidate application environment on PATH. The application script tested the installed command outside the checkout and built Web with locked dependencies. Selected output follows.

```text
95 passed in 4.80s
applications: 95 distinct passing tests
Returns policy: You can return unused items within 30 days.
ℹ pass 105
ℹ fail 0
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
ℹ fail 0
Designer browser walk passed
```

Hosted jobs, PowerShell and the repository-wide suite remain outside this independent run. Check the separate integration and security results before promotion.
