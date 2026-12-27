# G4 review of Studio identity · 8b31e32..a50d657

Code Reviewer · 2026-12-26 · [Brief](../briefs/studio-identity.md) · [Plan](../plans/studio-identity.md) · [ADR 231](../adr/231-studio-identity.md)

**Pass to G5.** No open findings after recheck.

| Severity | Location | Finding | Suggested fix | Resolution |
| --- | --- | --- | --- | --- |
| MINOR | tools/management_studio.py:77 | The browser explains the one-minute wait, but HTTP 429 omits the Retry-After header required by the API standard. | Send Retry-After with a conservative 60-second delay on 429 and check the header in test_limit. | Fixed in 1b5499e |

## Scope and checks

Reviewed all 19 changed files. The server selects a single authentication mode, pins the operator and scope before serving, and validates the session again after reading the request. It retains the database authorization path. Checked local factor consumption under concurrency, session rotation, idle and absolute boundaries, OIDC state consumption before exchange, signed claim validation, and the separation of user activity from snapshot and session polling.

The browser clears callback parameters and the tab binding before exchanging the code. I inspected the browser test for dialog expiry, role separation and storage checks. Actual Chrome and PostgreSQL execution belongs to G5. The CI lock adds the existing security extra's PyJWT package for the synthetic issuer. No SDK or schema change. Operator guidance and changelog are outside this commit range and should accompany handoff.

## Local evidence

Ran with the plan's Python environment and PYTHONPATH set to the checkout. Both pytest runs emitted the pytest-asyncio deprecation warning about the unset default fixture loop scope. Terminal summaries follow.

```text
$ python -m pytest -o addopts= -q tests/test_studio_{auth,identity,oidc}.py
.........................................................                [100%]
57 passed in 4.03s
$ python -m pytest -o addopts= -q tests/test_gate_workflows.py tests/test_management_studio.py
.......                                                                  [100%]
7 passed in 0.19s
```

## Recheck of 1b5499e

G4 passed. The sixth login attempt returns HTTP 429 with `Retry-After: 60`. The regression test verifies both values over loopback.

```text
$ python -m pytest -o addopts= -q tests/test_studio_identity.py::test_limit
.                                                                        [100%]
1 passed in 0.23s
```
