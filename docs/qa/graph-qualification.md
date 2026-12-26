# Phase 8 · Qualification record

**Pass for private synthetic trials on one host.** The [brief](../briefs/graph-qualification.md), [plan](../plans/graph-qualification.md) and [ADR 217](../adr/217-graph-qualification.md) set the scope. Use the [operator guide](../graph-qualification.md) to repeat the rehearsal. No customer data, remote host, public deployment or external action was used.

## Work history and acceptance

| Change | Verification |
|---|---|
| 3bf2589 | Fixed the legacy baseline at 7783d26 and chose client rollback with preserved history. |
| 79043de | Kept single-process resume coverage and added contention between two newly spawned workers after one approval. The test requires one NOT_READY, one completed outcome, one pay call with the expected execution key, one consume event and a durable receipt. |
| 88ff52c | Added 320 px keyboard navigation, rule edits, validation, version diff, original pinned definition, focus restoration and overflow checks in Chrome. |
| 6ce9269 | Added repeatable socket-only upgrade and rollback. Ran the full Python suite from a clean archive at this commit. |
| 2890944 | Fixed mypy diagnostics in the standalone upgrade probe and asserted the structured revocation code. Reran the rehearsal and qualified the installed wheel. No collected Python test or runtime file changed after the full regression. |

Independent [code review](../reviews/graph-qualification-code.md), [security review](../reviews/graph-qualification-security.md), [privacy review](../reviews/graph-qualification-compliance.md) and [QA](graph-qualification-independent.md) record their individual revision and scope. No runtime contract, license, dependency or package version changed.

## Upgrade and client rollback

The baseline enqueued a task before the guarded tables existed. The candidate installed its schema twice. The previous client ran with the original worker grant. The final inspector compared the whole visible guarded status with its saved snapshot and checked POLICY_REVOKED. The driver retains private lab files after server shutdown. Output excerpt follows.

```text
$ bash tests/durable/qualify_upgrade.sh
waiting for server to start.... done
server started
Baseline queued legacy work without guarded tables
Repeated install, paused, approved, dispatched once and retired plan
Previous client recovered identical receipt and completed pending work
Guarded status unchanged after rollback and new admission refused
waiting for server to shut down.... done
server stopped
```

## Legacy and current regression

Python 3.12.16 on macOS, isolated PostgreSQL 17 Unix socket and NATS on loopback. MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL were enabled. Both servers stopped after the run. Pytest-asyncio emitted its existing fixture scope warning.

```text
$ python -m pytest -q -o addopts= -rs --tb=short
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
4966 passed, 7 skipped, 5 subtests passed in 330.19s (0:05:30)
```

## Distribution and browser

Built offline from a git archive using python -m build --no-isolation. Installed the wheel outside the source tree without dependency resolution into a prepared environment. Verified the imported package path, compared three SQL assets byte for byte and checked the five browser assets. Ran Chrome against the installed server.

```text
Successfully built maple_oss-2.2.0.tar.gz and maple_oss-2.2.0-py3-none-any.whl
Installed SQL matches source
Verified all five assets in installed wheel
Designer browser walk passed
$ node --test tests/designer/canvas.test.mjs
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
```

The first wheel test directory contained tests alone. Six crash tests failed during fixture imports.

```text
E   ModuleNotFoundError: No module named 'examples'
6 failed, 245 passed, 5 warnings in 2.71s
```

Restored the repository examples and pytest configuration in a new directory without a maple source package. Rechecked the installed module path and ran the same selection on a new isolated cluster. These tests overlap the full suite.

```text
$ python -m pytest -q -o addopts= -rs --tb=short tests/durable/test_guard*.py tests/durable/test_crash.py tests/designer tests/{connect,observe,harness}/test_guardrails.py tests/autonomy/{test_*stages,test_stage_policy,test_invoice_guardrails}.py
251 passed in 5.96s
```

## Static and dependency checks

Header checker, Black, isort, Flake8, mypy and Bandit on maple. The two changed Python test files also passed formatting, imports, lint and mypy. Local cached PyPI responses matched every installed Python distribution by exact name and version. Output excerpts follow.

```text
All 210 files have proper license headers
All done! ✨ 🍰 ✨
210 files would be left unchanged.
0
Success: no issues found in 210 source files
CHECKS_OK
installed 91 matched 91 oldest 2026-12-25 02:33:02+00:00 newest 2026-12-25 02:33:03+00:00
unmatched []
cached findings []
```

The advisory snapshot has a cutoff. Before release refresh Python and Node checks, run the exact release commit and complete manual assistive technology and hardware testing. The seven skips, cross-host behavior, 24-hour soak and retention across backups remain outside this evidence.
