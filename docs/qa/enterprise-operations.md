# Enterprise operations · local qualification

The [brief](../briefs/enterprise-operations.md), [ADR 218](../adr/218-enterprise-operations.md), [plan](../plans/enterprise-operations.md) and [operator guide](../enterprise-operations.md) define the intended deployment. Baseline 5bea4cd. Implementation 965a1e8. Synthetic workload only.

## Work and review trail

| Commit | Change | Verification |
|---|---|---|
| c7c6261 | Frozen service boundaries and acceptance | No new runtime dependency or public root export |
| 3015d65 | Fixed-field logging, trace context, bounded history, rotation and counters | Invalid metadata, mutation, exporter failure, rotation and trace attributes |
| 10babbf | Readiness, drain and SLO report | Concurrent saturation, permanent drain, exact budget math, large and empty cases |
| 2518372 | SQLite admission | Process contention, policy mismatch, rollback, restart, private file enforcement |
| 2e8b4ee | Request boundary and HTTP integration | Authentication, rate rejection, application dispatch, request and trace propagation |
| 405e731 | PostgreSQL shared authority | Eight weighted calls from separate instance objects, exactly two accepted for four units, reinitialization preserved consumption |
| f8d03f5 | Incident CLI and Observe projection | Check exit codes, trace correlation, tenant mismatch, idempotent ledger replay |
| 9ba4166 | Disambiguate test module names | First full run stopped at collection alongside Connect's test_console.py. Renamed operations test, no assertions removed |
| aff00f0 | Validate all PostgreSQL balances before expiry | Seven corrupt key or balance cases in active and expired windows, denial on both initialization and admission |
| 8701628 | Verify SQLite state writes and expiry row counts | Silent update and delete failures roll back without reopening an exhausted window |

The initial Web test exposed statuses 500, 500, 429 instead of 401, 200, 429. The adapter now instruments the Web server's response-only method. After the correction the combined HTTP and operations checks reported the following.

```text
124 passed, 13 subtests passed in 29.20s
```

See the independent [code review](../reviews/enterprise-operations-code.md), [security review](../reviews/enterprise-operations-security.md) and [QA report](enterprise-operations-independent.md). The two quota blockers are closed. The [privacy review](../reviews/enterprise-operations-privacy.md) also found nested requests could inherit another tenant’s trace. Commit 965a1e8 isolates trace contexts by boundary, restores the parent trace on return and rejects mismatched recorder reuse. Raw operational records omit actor, URL, payload, credentials and exception text. Host logging outside this layer remains the operator's responsibility.

## Installed distribution

Built offline archives from 8701628 and 965a1e8 and installed the wheel to a separate directory. A temporary helper named http.py initially shadowed the Python standard library. Renamed the helper outside the checkout and verified the installed module path before testing. Used repository tests and the separate Web gateway file with no source copy of maple on the test path. A local socket-only PostgreSQL instance exercised the shared writer.

```text
Successfully built maple_oss-2.2.0.tar.gz and maple_oss-2.2.0-py3-none-any.whl
Verified operations imports from installed wheel
$ python -m pytest -q -o addopts= --tb=short tests/operations tests/durable/test_operations.py
60 passed in 1.17s

$ python -m pytest -q -o addopts= --tb=short tests/operations tests/durable/test_operations.py
61 passed in 1.18s
```

## Operator walkthrough

Executed both Python examples against the installed wheel. An eight-thread pool submitted 32 synthetic attempts to a single component budget of 12. Seven other components each submitted one successful observation. The CLI filtered by request ID without changing aggregate totals. The SLO check detected the deliberate breach. Chrome opened the [generated report](enterprise-operations.png) offline. At each width both tables were present, Tab focused a scrollable region and the document width fit the viewport.

```text
MAPLE_RATE_LIMIT_EXCEEDED
SEV2
True
32 concurrent attempts, 12 accepted, 20 limited
1 match, 39 observations
check exit 1
1360 2 [ 'region', true ]
320 2 [ 'region', true ]
```

## Static checks

License headers, Black, isort, Flake8, mypy and Bandit ran against the package. The cached Python advisory inventory covered all 91 distributions through December 25, 2026. A current online audit is separate.

```text
All 219 files have proper license headers
All done! ✨ 🍰 ✨
219 files would be left unchanged.
0
Success: no issues found in 219 source files
CHECKS_OK
```

## Integrated regression

Clean git archives with PostgreSQL on a dedicated Unix socket, loopback NATS, MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. Python 3.12.16 on macOS. The existing unset pytest-asyncio fixture scope warning remains. The first complete run used 9ba4166 before the two quota fixes. Counts overlap the focused tests.

```text
5016 passed, 7 skipped, 5 subtests passed in 333.50s (0:05:33)
```

Quota corrections at 8701628

```text
$ python -m pytest -q -o addopts= -rs --tb=short
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5026 passed, 7 skipped, 5 subtests passed in 336.33s (0:05:36)
```

## Process contention

An additional local exercise loaded the wheel from 965a1e8 outside the checkout. Four spawned Python processes used separate connection factories, one private PostgreSQL writer, one shared deployment and one tenant. Each issued ten attempts with cost two. Limits were six units per tenant, four per actor and ten per service. Each process wrote its own private JSONL file. The verifier checked dispatch counts, the actor ceiling, every request ID, and a fresh client's rejection after worker exit.

```text
4 processes, 40 attempts, 3 dispatches, 37 quota rejections, 40 distinct request IDs
Independent client after process exit returned 429
```

## Final regression after trace isolation

Archive 965a1e8, same isolated suite configuration. All operational code is included. Later changes are documentation only.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5027 passed, 7 skipped, 5 subtests passed in 328.11s (0:05:28)
```

The seven skips cover optional Protobuf and broker conditions. Both temporary services stopped. Cross-host validation, a live OpenTelemetry SDK and collector, physical assistive technology, continuous alert scheduling, production retention and the deferred 24-hour soak remain unverified.
