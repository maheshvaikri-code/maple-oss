# MAPLE Web phases 1–4 · local qualification

24 December 2026 · macOS · [Operator guide](../../apps/maple-web/PLATFORM.md) · [Review](../reviews/web-platform.md)

## Work and evidence

| Phase | Implementation | Verification |
|---|---|---|
| 1 | fdde839 worker SDK, d31a7ff offline desk, b609132 local package, dc1269d reproducibility | Independent custom doubling worker, parallel numeric agents, overload, cancellation, cleanup, invalid data and 320 px viewport. Type-checked an isolated consumer after offline npm install. |
| 2 | 7eda7b1 Core catalog and f451439 integration | Separate processes for gateway and worker. PostgreSQL on loopback TCP reported `[True, 'TLSv1.3']`. Summary used two parallel steps and reduction. Comparison also completed. |
| 3 | b5c6944 sessions and fd32c04 fixes | Two workspaces, three submitter logins and a distinct worker login. Verified own reader success, foreign result denial, role checks, expiry, revocation, corrupt storage and account change. |
| 4 | 9e2c17f outbox and f451439 SDK transport | Queued while offline. Restored after reload. Intercepted and dropped a real successful POST response, then replayed to the same receipt. Closed the submitting page, ran the worker and recovered results in another page. |

A separate CLI restart test stopped the server, rotated handles, reopened the same origin and replayed an identical request against the same database.

```text
CLI restart passed. Old token rejected, same scope and receipt, recovered result, token file removed.
```

## Clean build

Git archive dc1269d with Node 24, TypeScript 5.9.3, Python 3.12 and a private PostgreSQL 17 test cluster. Used npm ci --offline --ignore-scripts, npm run pack:sdk, cmp, Node tests, unittest discovery under apps/maple-web, browser.mjs, outbox.mjs, connected.mjs, extension.mjs and platform_trial.py. The extension test used the local offline demo. The first package comparison differed in permission metadata only. The regression failed before normalizing staged files and passed afterwards. Output excerpts follow.

```text
SDK archives identical
ℹ tests 33
ℹ suites 0
ℹ pass 33
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 318.422625
Ran 28 tests in 0.382s

OK
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
Outbox Chrome passed: validation, isolation, replay, concurrent tabs, capacity, tamper rejection
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
MV3 passed: toolbar grant, keyboard read, unchanged demo, reset, invalid data, safe text, exact URL, no requests
Processed
Processed
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
Consumer type check passed
```

Black, flake8, isort and diff whitespace checks exited successfully. Strict mypy with imported sources followed silently and npm audit reported

```text
Success: no issues found in 12 source files
Success: no issues found in 1 source file
found 0 vulnerabilities
```

## Repository regression

The separate repository suite ran concurrently with app integration. It used temporary PostgreSQL and NATS with the harness drill enabled. No repository runtime files changed.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
3454 passed, 7 skipped, 5 subtests passed in 339.95s (0:05:39)
```

Test clusters stopped. No multi-host, external IdP, sustained load, production deployment or non-Chromium qualification. The 24-hour soak remains deferred.
