# Phase 2 · Local identity verification

Local change from 681f0ee through 830458b on top of the Phase 1 engineering checks. All tests use synthetic actors and keys. The [implementation guide](../enterprise-identity.md) describes the single-tenant boundary. See the [review](../reviews/enterprise-identity.md), [security assessment](enterprise-identity-security.md) and [independent QA](enterprise-identity-independent.md).

## Test history

The initial listener delivered incomplete error responses for early denials. Reading the bounded rejected body fixed those tests. The first complete run at b62cd11 passed, but independent review then found a second read in agent resume and cancel and conflicting media types accepted on approval. I reproduced both and added regression tests. The correction centralizes draining, rejects conflicting media types and restricts lengths to ASCII digits. Selected output follows in execution order.

```text
3 failed, 5 passed in 3.87s
98 passed in 3.98s
5160 passed, 7 skipped, 5 subtests passed in 344.73s (0:05:44)
2 failed, 8 deselected in 1.15s
3 failed, 1 passed, 10 deselected in 2.27s
14 passed in 7.20s
```

## Integrated checks

Ran the identity step from the CI workflow on macOS with Python 3.12. Used a temporary CA, server and client certificates, a separate signing key, a private TLS listener, and real in-memory approval and input stores. Exercised authority loss, key rotation, token expiry, review assignments, body validation and audit refusal. In a clean archive, built and installed the wheel into a temporary directory using cached build tooling. Verified import location outside the checkout. Ran license, Black, isort, flake8, mypy and Bandit on Core.

```text
104 passed in 7.10s
identity: 104 distinct passing tests
Wheel imports verified EnterpriseRunServer AccessTokens AccessPolicy
All 222 files have proper license headers
222 files would be left unchanged.
Success: no issues found in 222 source files
```

## Final full regression

Clean Git archive of 830458b on Python 3.12. Used a socket-only disposable PostgreSQL cluster, local NATS, MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. Ran `python -m pytest -q -o addopts= -rs --tb=short`. Test selections above overlap the full suite.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5166 passed, 7 skipped, 5 subtests passed in 347.54s (0:05:47)
waiting for server to shut down.... done
server stopped
```

The existing pytest-asyncio fixture scope warning remains. Hosted CI, live identity providers, real credentials and production deployment were outside this run.
