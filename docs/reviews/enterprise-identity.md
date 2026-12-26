# G4 review of enterprise identity at b62cd11

Code Reviewer · 2026-12-26 · enterprise and startup profiles enabled

Reviewed `681f0ee..b62cd11` against the [brief](../briefs/enterprise-identity.md) and [plan](../plans/enterprise-identity.md). The opt-in listener, token verification, host policy, reviewer assignment, documentation and CI evidence are in scope. I traced dispatch into the inherited handlers and ran the focused suites plus two additional loopback checks.

## Verdict

Return to build. Both findings remain open.

| Severity | Location | Finding and required regression |
|---|---|---|
| BLOCKER | maple/autonomy/enterprise.py:80 and maple/autonomy/server.py:4053,4073 | The enterprise handler reads POST before final admission. Resume and cancel then drain the same body again. This delays dispatch until socket timeout after the final checks. Event and restore error paths also drain. Skip the inherited drain when the body is cached and retain it on early rejection. Verify prompt responses over TLS. |
| MAJOR | maple/autonomy/enterprise.py:73 and maple/autonomy/server.py:3085 | Conflicting Content-Type headers let a decision mutate state because the inherited reader uses only the first header. Require one JSON content type and a single decimal length. Test that ambiguous POST metadata fails before audit and leaves the request pending. |

## Evidence

Focused tests with the supplied virtual environment, excluding the pytest-asyncio configuration warning from the excerpt.

```text
PYTHONPATH=$PWD /tmp/maple-durable-1223/env/bin/python -m pytest -o addopts= -q tests/security/test_access_{policy,token}.py tests/autonomy/test_enterprise_server.py tests/test_engineering_evidence.py
........................................................................ [ 55%]
..........................................................               [100%]
130 passed in 5.85s
```

Using the test Lab with no agent registry, POST an empty JSON object to `/v1/agents/demo/runs/one/resume` with agent:resume and a two-second client timeout. Printed exception class, message and audit count.

```text
TimeoutError The read operation timed out 1
```

Using a fresh Lab, send the normal approval body with two Content-Type headers in order, application/json and text/plain. Printed HTTP status and stored approval state.

```text
200 approved
```

## Final G4 verdict at 830458b

**Pass.** Both findings are resolved at `830458b`. Reviewed the incremental diff and repeated the original loopback probes with real socket reads and a two-second client timeout. Resume and cancel returned the expected 503 for the unconfigured registry, each with a single audit entry. The conflicting media types returned 400 with the approval pending and zero admissions.

```text
resume 503 1
cancel 503 1
types 400 pending 0
```

Repeated the focused command above, including new cases for duplicate headers, signed and separated lengths, resume and cancel. The same pytest-asyncio configuration warning remains.

```text
........................................................................ [ 52%]
................................................................         [100%]
136 passed in 9.05s
```
