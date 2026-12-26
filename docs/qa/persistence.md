# Phase 5 database qualification · 26 December 2026

[Brief](../briefs/persistence.md) · [Upgrade guide](../persistence.md) · [G4](../reviews/persistence.md) · [Independent QA](persistence-independent.md) · [Security](persistence-security.md)

Local macOS Python 3.12 with isolated SQLite files, PostgreSQL 17 and loopback NATS. Base 6cac064. Final regression at 4110d8b. The next commit formatted a single conditional. Targeted checks at 506432a and the documentation commit followed. The test selections overlap.

## Failure history and corrections

Initial StateStore, initial schema validation, independent review cases and pre-upgrade trigger checks respectively produced these failures before correction.

```text
7 failed in 5.30s
21 failed, 7 passed in 0.12s
3 failed, 16 passed in 0.12s
2 failed, 13 passed in 0.06s
```

The database lock now covers version comparison, allocation and mutation. An indexed maximum protects both set and delete from a regressed clock. Unexpected trigger writes cause rollback, and pre-upgrade triggers prevent migration. PostgreSQL verifies the required keys and constraints. The drill accepts the exact expected SQLSTATE through the specific driver cleanup exception chain, with no retry.

## SQLite compatibility and concurrency

In five separate processes, imported old Core from a Git archive of 6cac064, then the new archive twice, then the prior client, then the new client. Each opened StateStore, inbox, evaluation, Designer, Observe, shared Connect controls and journal, quota and Connect audit. Verified the StateStore value, preserved quota denial and original audit row, and ran integrity_check and foreign_key_check on eight files at each step. The old client did not write StateStore after upgrade. A separate race used eight spawned processes with one barrier and one expected revision. The query plan is for the maximum live version.

```text
seed verified 8 files previous
upgrade verified 8 files source
repeat verified 8 files source
rollback verified 8 files previous
inspect verified 8 files source
commits 1 mismatches 7
[(3, 0, 208, 'SEARCH state_entries USING COVERING INDEX state_revision')]
```

## PostgreSQL compatibility and CI

Ran bash tests/durable/qualify_upgrade.sh with the previous client pinned at 7783d26 after the catalog fixes. These are disposable socket-only databases. The script retains its private lab for investigation. No production changes.

```text
Baseline queued legacy work without guarded tables
Repeated install, paused, approved, dispatched once and retired plan
Previous client recovered identical receipt and completed pending work
Guarded status unchanged after rollback and new admission refused
waiting for server to shut down.... done
server stopped
```

The initial local workflow extraction selected only the two report readers and failed on absent durable.xml. Ran all three final steps from durable.yml including the database job and XML checks. This selection includes credential rotation and promotion, interrupted DDL rollback, prior permissions, repeat install, concurrent writes and drift rejection.

```text
============================= 892 passed in 47.35s =============================
durable: 892 distinct passing tests
waiting for server to shut down.... done
server stopped
tests=892 skipped=0
```

## Regression and static checks

Ran python -m pytest -q -o addopts= -rs --tb=short with JUnit output on a clean archive. Enabled MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL. The existing pytest-asyncio default fixture loop scope warning remains. Both private services shut down. Black, isort, Flake8 and mypy passed on Core and the changed Python files. The Core medium/high Bandit gate passed. See the separate security report for a pre-existing medium finding on the tools XML reader.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5462 passed, 7 skipped, 5 subtests passed in 347.58s (0:05:47)
All 225 files have proper license headers
All done! ✨ 🍰 ✨
225 files would be left unchanged.
0
Success: no issues found in 225 source files
CHECKS_OK
18 files would be left unchanged.
Success: no issues found in 18 source files
```

## Installed applications and package checks

At 6a44052, built isolated archives offline, checked the wheel for maple/_sqlite_schema.py, installed Core and Bot using cached dependencies, ran tools/check_applications.sh, Web unittest discovery and the connected Chromium test. Output excerpts follow.

```text
Distribution secret scan clean for wheel and source archive.
96 passed in 3.61s
applications: 96 distinct passing tests
ℹ pass 105
ℹ fail 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
ℹ fail 0
Designer browser walk passed
Ran 94 tests in 1.330s

OK (skipped=2)
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
```
