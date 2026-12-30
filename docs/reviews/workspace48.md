# G4 review of the private Workspace lab

Code Reviewer · 2026-12-29 · `57869def..0bbba307` and correction `8a06bd20`

Reviewed against the [brief](../briefs/workspace48.md), [plan](../plans/workspace48.md) and [ADR 261](../adr/261-workspace-team.md).

## Finding

| Severity | Location at 0bbba307 | Impact and correction | Resolution |
|---|---|---|---|
| Major | tools/_workspace_pg.py lines 84 and 188 | Validation inside the database transaction converted denied tenants and roles into database errors. Check identities before opening the transaction. | Fixed in 8a06bd20. The regression test fails if a denied request opens a transaction. |

Direct TeamStore probes on a disposable PostgreSQL cluster before correction produced the following output.

```text
state ('green', 'author') DurableError DATABASE_ERROR
state ('red', 'unknown') DurableError DATABASE_ERROR
replay ('green', 't') DurableError DATABASE_ERROR
report ('green',) PermissionError unknown tenant
```

Repeating those calls on a fresh cluster after correction produced the expected denials.

```text
state ('green', 'author') PermissionError unknown tenant
state ('red', 'unknown') PermissionError unknown role
replay ('green', 't') PermissionError unknown tenant
report ('green',) PermissionError unknown tenant
```

## Scope and evidence

Checked the launch options, key and listener separation, replay and parent checks, transaction boundaries, audit rollback, constrained model requests, partial usage and price coverage, browser refresh behavior and workflow wiring. The summary covers committed activity only. Model checks used a loopback stub. Release documentation was being prepared separately.

Selected output from the review runs follows. PostgreSQL tests used the isolated cluster fixture with MAPLE_TEST_POSTGRES=1. Pytest also emitted a pytest-asyncio deprecation warning about the default fixture loop scope.

```text
$ python -m pytest -q -o addopts= tests/test_workspace_{answer,telemetry,team}.py
................................................                         [100%]
48 passed in 2.52s
$ python -m pytest -q -o addopts= tests/test_workspace_pg.py
......                                                                   [100%]
6 passed in 0.70s
$ node apps/maple-web/tests/workspace-team.mjs
Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.
$ python -m pytest -q -o addopts= tests/test_workspace_pg.py
.......                                                                  [100%]
7 passed in 0.57s
```

Inspected the 1280px reviewer, 1440px Studio and 360px Studio captures. A separate in-memory Playwright probe focused Approve, rejected revision 2 from another session, then resubmitted changed text before the next poll. Chrome reported the following result.

```text
Reviewer retained v2, disabled approval, focused refresh, loaded v4 on explicit refresh.
```

## Model selection follow-up through 563e026a

Reviewed the plan amendment and the delta from 8a06bd20. A CLI probe intercepted Team.open before launch. The default left inference off, the shorthand selected 8B and explicit 1.7B stayed selected.

```text
[] (False, None, None)
['--qwen'] (False, 'qwen3-8b', None)
['--qwen', 'qwen3-1.7b'] (False, 'qwen3-1.7b', None)
```

On a fresh isolated cluster I installed the 8a06bd20 schema, committed a synthetic model event, ran the new installer twice and checked the original report for equality. I added a 1.7B event and printed the newest-first model IDs and summary. The earlier event kept its unknown identity.

```text
['qwen3-1.7b', None] {'count': 2, 'p95Ms': 1, 'promptTokens': 4, 'completionTokens': 6, 'costNusd': None}
$ python -m pytest -q -o addopts= tests/test_workspace_pg.py tests/test_workspace_answer.py tests/test_workspace_telemetry.py tests/test_workspace_team.py
........................................................                 [100%]
56 passed in 3.09s
```

The loopback stub covered mismatched model rejection. No live Qwen request was made in this review. A Playwright probe with a synthetic snapshot read these model cells in Chrome.

```text
[ 'qwen3-1.7b', 'qwen3-8b', 'Unknown' ]
```

## Verdict

**Pass G4.** The major finding is resolved. No open blockers. Full verification and release documentation remain separate gates.
