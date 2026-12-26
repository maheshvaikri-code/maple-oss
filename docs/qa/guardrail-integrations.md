# Phase 6 verification record · 2026-12-25

Candidate 725fa0c on feat/guardrails-graph. See [scope](../briefs/guardrail-integrations.md), [architecture](../adr/215-guardrail-integrations.md), [independent QA](guardrail-integrations-independent.md), [code review](../reviews/guardrail-integrations-code.md) and [security review](../reviews/guardrail-integrations-security.md). The code review's 128-character guarded operation limit was documented in 4f1c6d8. No dependencies changed. The main dependency audit was historical. No network advisory lookup, production call, real model or remote deployment was part of verification.

## Focused tests

Executed all changed test files using pytest with repository addopts cleared and a private PostgreSQL 17 socket. The first result below is Python 3.11.18, the second Python 3.12.16. The independent QA engineer repeated the selection.

```text
60 passed in 0.44s
60 passed in 0.41s
```

- [Agent usage](../../tests/autonomy/test_guard_observe.py) paired a scripted model response with the Core event stream. Eight input tokens at two nanoUSD and four output tokens at five nanoUSD yielded 36 nanoUSD. No private prompt or response was present in the report.
- [Two-worker trace](../../tests/durable/test_guard_trace.py) verified the database review, dispatch and outcome through separate worker registrations and a synthetic Gateway. Replaying the same charge and polling the same events did not increase totals. The rejected operation made zero handler calls. An existing opaque intent still required reconciliation. Test canaries covered the rule ID, revision, raw run ID, input, credential, response, login names and worker token.
- [Harness](../../tests/harness/test_guardrails.py) distinguished attempted edges from committed coverage, including failed forks. [Connect](../../tests/connect/test_guardrails.py) exercised synchronous and asynchronous registry calls, direct calls and adapters. [Observe](../../tests/observe/test_guardrails.py) verified malformed batches, ledger capacity and callback failure counts.

## Packaging and contention

Built from the reviewed archive using existing cached build tools, installed into an isolated target and ran both [examples](../guardrail-integrations.md) outside the source tree. Four spawned Python processes then projected the same 256 synthetic events into a shared tenant ledger. Each producer added a denial and one priced model event and replayed its charge. The aggregate below gives inserted transitions, charges and duplicate charges. The test also checked the report, rows and database file for private marker strings.

```text
Successfully built maple_oss-2.2.0.tar.gz and maple_oss-2.2.0-py3-none-any.whl
Installed example passed
Installed example passed
new rows by category (256, 4, 0)
events 264 cost_nusd 160 denials 4
```

Production checks included Black, isort, flake8, mypy, Bandit and header validation.

```text
All 206 files have proper license headers
206 files would be left unchanged.
0
Success: no issues found in 206 source files
```

## Full regression

Clean archive of 725fa0c on Python 3.12 with a dedicated PostgreSQL socket, loopback NATS, MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. Both temporary servers stopped after the run. The existing pytest-asyncio fixture scope warning remains.

```text
python -m pytest -q -o addopts= -rs --tb=short
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
4933 passed, 7 skipped, 5 subtests passed in 336.70s (0:05:36)
```
