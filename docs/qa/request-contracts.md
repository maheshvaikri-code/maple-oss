# Phase 3 qualification · 2026-12-26

[Brief](../briefs/request-contracts.md) · [Code](../reviews/request-contracts.md) · [Independent QA](request-contracts-independent.md) · [Security](request-contracts-security.md) · [Scope](../reviews/request-contracts-scope.md)

Local implementation 1963102, base 6281d75. Python 3.12 on macOS. Selections overlap. Counts below are separate runs.

## Failure history

The initial network corpus exposed malformed requests reaching local and enterprise handlers. Review then caught a separate path for empty commands and a blocked read on a rejected upload. Excerpts from the two runs follow.

```text
4 failed, 3 passed in 2.36s
FAILED tests/test_request_contracts.py::test_bodyless_commands_still_validate_headers[None]
FAILED tests/test_request_contracts.py::test_bodyless_commands_still_validate_headers[0]
FAILED tests/test_request_contracts.py::test_invalid_framing_does_not_wait_for_an_unsent_body
3 failed, 7 passed in 7.08s
```

Commit 1963102 validates optional headers and caps rejected body reads at half a second. The shared corpus also sends a complete object shorter than the declared size on plain HTTP. See the code review for the separate mTLS probe.

## Contract and build checks

Ran the contracts shell step from ci.yml locally, the evidence and workflow fixtures, then the contract, enterprise, Designer and operations checks. Ran license headers, Black, isort, Flake8, mypy and Bandit on maple. All exited successfully. The existing pytest-asyncio fixture loop scope warning remains.

```text
120 passed in 5.16s
contracts: 120 distinct passing tests
46 passed in 4.82s
152 passed in 13.38s
All 224 files have proper license headers
All done! ✨ 🍰 ✨
224 files would be left unchanged.
0
Success: no issues found in 224 source files
CHECKS_OK
```

## Installed applications

Built Core and Bot offline from a clean archive. Ran pip check, tools/check_applications.sh, Web unittest discovery and the connected Chromium test. Web discovery includes two skips. No partner or production systems were used.

```text
No broken requirements found.
96 passed in 12.45s
applications: 96 distinct passing tests
ℹ pass 105
ℹ fail 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
ℹ fail 0
Designer browser walk passed
Ran 94 tests in 3.330s

OK (skipped=2)
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
```

## Full regression

Clean archive of 1963102 with disposable socket-only PostgreSQL and loopback NATS. Set MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. Ran `python -m pytest -q -o addopts= -rs --tb=short`. Both services shut down after the run.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5288 passed, 7 skipped, 5 subtests passed in 401.17s (0:06:41)
```

## Separate reliability finding · identity drill

The earlier archive a8c5d23 failed tests/durable/test_identity_drill.py in test_rotation_and_promotion.

```text
E   RuntimeError: expected specific authentication refusal
1 failed, 5278 passed, 7 skipped, 5 subtests passed in 412.50s (0:06:52)
```

The HTTP correction does not address this intermittent failure. In three instrumented temporary drills the outer driver error lacked the requested code. A separate probe alternated the revoked sender and incorrect successor password 30 times each on a disposable primary and recorded exception types and SQLSTATE only. All 60 chains contained the expected refusal. In 42 the driver's close operation masked it. Excerpts from the diagnostic and sorted counts follow.

```text
InterfaceError None
BrokenPipeError None
DatabaseError 28000
  42 BrokenPipeError None
  30 DatabaseError 28000
  30 DatabaseError 28P01
  42 InterfaceError None
   1 active write denied and session terminated
  30 expected 28000
  30 expected 28P01
```

Track separately in tools/durable_identity_drill.py. Preserve the exact SQLSTATE requirement and the rejection of plain connectivity failures. No drill, database or driver behavior changed in Phase 3.
