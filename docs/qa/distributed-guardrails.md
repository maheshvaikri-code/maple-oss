# Phase 5 verification · 2026-12-25

The [brief](../briefs/distributed-guardrails.md) and [architecture](../adr/214-distributed-guardrails.md) cover the private backend on feat/guardrails-graph. Candidate runtime 131c9fe. Local macOS, isolated PostgreSQL 17, scripted handlers and separate login roles. No external services or remote-machine trial.

## Build and reviews

- Added guarded plan pins, runs, event records and a database entry point under the existing transactional installer. The owner installed twice and reinstalled on a populated schema. Existing static graph tests reported `17 passed in 0.23s`.
- Admission, authority, worker and process checks first reported `53 passed in 1.38s`. Fresh review found two clock reads could classify a pending effect inconsistently at expiry. Additional regressions showed that a removed reviewer still authorized dispatch and a ready row with an unresolved intent was claimable. Those tests reported `2 failed, 15 deselected in 0.14s` before correction. One locked time sample now decides reclaim eligibility, which also requires an absent intent.
- Review identified a possible worker expiry during the reviewer row lock wait. The deterministic held-lock regression reported `1 failed, 14 deselected in 3.14s`. The routine now skips locked reviewer grants, requires fresh review and verifies registration and deadlines before consumption.
- Final independent [code review](../reviews/distributed-guardrails-code.md), [security review](../reviews/distributed-guardrails-security.md) and [QA](distributed-guardrails-independent.md) signed off. The advisory scan evidence is from the previous main CI run. There were no dependency changes or external audit calls.

Targeted command on Python 3.11.18 and 3.12.16 with the disposable cluster enabled

```text
python -m pytest -q -o addopts= tests/durable/test_guard*.py --tb=short
56 passed in 1.68s
56 passed in 2.00s
```

Production module checks included Black, isort, flake8, mypy, Bandit and header validation.

```text
All 203 files have proper license headers
203 files would be left unchanged.
0
Success: no issues found in 203 source files
CHECKS_OK
```

PostgreSQL EXPLAIN selected the guard_runs primary key for a locked run lookup and a backward scan of guard_events_pkey for recent events. This checks access paths on a small fixture. No capacity claim is derived from it.

## Package, restart and process-loss drills

Built the 0d0c8e1 archive with cached build tools and installed its wheel into a separate target directory without fetching dependencies. The code and test files match 131c9fe. Ran the local invoice and the [two-worker example](../distributed-guardrails.md) outside the source tree. The latter installs the routines from the wheel.

Two 12,345-unit synthetic invoices were interrupted and independently approved. Stopped and restarted the disposable PostgreSQL server. A new Python process consumed one review. For the other invoice a one-second lease holder flushed a synthetic receipt to a file and exited with code 41 inside the handler before returning. After expiry a different worker claimed the run. The file contained exactly one entry for each run. An operator closed the uncertain run with a case reference. The database was stopped afterward.

```text
Successfully built maple_oss-2.2.0.tar.gz and maple_oss-2.2.0-py3-none-any.whl
Wheel invoice passed
Two-worker invoice returned synthetic
Two grants committed before database restart
New process after PostgreSQL restart consumed the first grant
After worker exit 41: needs_reconciliation, no replay, resolved with evidence
```

This verifies the selected recovery paths. It does not establish exactly-once delivery to an external provider, tolerance of a compromised worker, database failover across hosts or a throughput objective.

## Full regression

A clean Git archive of 131c9fe ran with an isolated Unix-socket PostgreSQL cluster, loopback NATS, MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. The temporary servers shut down after the run. Existing pytest-asyncio fixture-scope warning retained.

```text
python -m pytest -q -o addopts= -rs --tb=short
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
4884 passed, 7 skipped, 5 subtests passed in 329.90s (0:05:29)
```
