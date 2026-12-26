# Phase 8 qualification · 2026-12-26

Local macOS engineering branch feat/recovery-assurance, base 956fe5c. Drills, checks and workflow at 9cf790c. [Brief](../briefs/assurance.md), [plan](../plans/assurance.md), [decision](../adr/226-assurance.md), [operator guide](../recovery-assurance.md), [code review](../reviews/assurance.md), [security](assurance-security.md) and [independent QA](assurance-independent.md).

## Work history

- 551fc07 and 52c7bb8 froze the acceptance conditions, per-scenario metrics and rejection rules. The original private labs passed at the base revision. Their early timing endpoints excluded part of application recovery. Selected baseline output follows.

~~~text
restore through reinstall and reconciliation: 0.255s
queued task completed after reconciliation, both servers stopped
writer excluded, receipt and fork verified in 0.287s
refused AUTHORIZATION_CONSUMED
synchronous replacement verified, 1/1 results, all servers stopped
~~~

- 3d86bcb verified backup and restored trees against the stopped source and compared logical inventory and receipts before dispatch. 3004c9a extended fenced promotion through replacement and verification of both results. 3cc19b6 added the two-revision rolling drill. fafc6ad added machine-readable evidence from isolation and wire cuts. 9cf790c integrated the six checks and durable CI. d7f874c addressed the documentation finding with the operator guide and changelog.
- Python 3.12, PostgreSQL 17.12, private Unix sockets, synthetic inputs, fixed prior Git revision. No production system, hosted worker, model service or public deployment. The testing tools retain private lab directories on disk. Raw paths are omitted here.

## Application recovery

Three successive runs of python -m tools.recovery_assurance with unused MAPLE_PG environment settings. Each produced one JSON object, exit zero and empty stderr. Timings include the checks specified in the [operator guide](../recovery-assurance.md#what-gets-measured). No elapsed time comparison to the narrower baseline endpoints is appropriate.

| Run | Verified restore ms | Fenced failover and replacement ms | Worker isolation ms | Slowest rolling probe ms | Lost / acknowledged |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 374.318 | 843.951 | 3096.417 | 90.632 | 0 / 5 |
| 2 | 361.772 | 927.307 | 3083.022 | 70.276 | 0 / 5 |
| 3 | 344.231 | 887.769 | 3068.584 | 89.114 | 0 / 5 |

Each run verified 1,041 files, two writer-authorization refusals, two provider calls with one update, one recovered ambiguous receipt, seven successful probes and two registration overlaps. The ambiguous receipt and rolling probes are separate from the five acknowledged receipts at risk. No proof of uninterrupted service between probes, independent physical fencing or a time-based production RPO. The 60-second targets are local acceptance criteria. The seven rolling probes each have an additional 15-second budget.

~~~jsonl
{"acknowledged": 5, "budget_ns": 60000000000, "lost": 0, "profile": "maple.recovery/1", "scenarios": {"failover": {"acknowledged": 2, "recovered": 2, "recovery_ns": 843950792, "refusals": 2, "replicas": 1}, "partition": {"acknowledged": 1, "provider_calls": 2, "recovered": 1, "recovery_ns": 3096416791, "updates": 1}, "restore": {"acknowledged": 2, "recovered": 2, "recovery_ns": 374318084, "verified_files": 1041}, "rolling": {"completed": 7, "overlaps": 2, "probes": 7, "worst_probe_ns": 90632000}, "upgrade": {"guarded_upgrade": 1, "prior_client": 1, "rollback_verified": 1}, "wire": {"conflicts": 1, "precommit_rows": 0, "recovered": 1}}, "status": "passed"}
{"acknowledged": 5, "budget_ns": 60000000000, "lost": 0, "profile": "maple.recovery/1", "scenarios": {"failover": {"acknowledged": 2, "recovered": 2, "recovery_ns": 927307125, "refusals": 2, "replicas": 1}, "partition": {"acknowledged": 1, "provider_calls": 2, "recovered": 1, "recovery_ns": 3083022000, "updates": 1}, "restore": {"acknowledged": 2, "recovered": 2, "recovery_ns": 361772292, "verified_files": 1041}, "rolling": {"completed": 7, "overlaps": 2, "probes": 7, "worst_probe_ns": 70275625}, "upgrade": {"guarded_upgrade": 1, "prior_client": 1, "rollback_verified": 1}, "wire": {"conflicts": 1, "precommit_rows": 0, "recovered": 1}}, "status": "passed"}
{"acknowledged": 5, "budget_ns": 60000000000, "lost": 0, "profile": "maple.recovery/1", "scenarios": {"failover": {"acknowledged": 2, "recovered": 2, "recovery_ns": 887768792, "refusals": 2, "replicas": 1}, "partition": {"acknowledged": 1, "provider_calls": 2, "recovered": 1, "recovery_ns": 3068584375, "updates": 1}, "restore": {"acknowledged": 2, "recovered": 2, "recovery_ns": 344231167, "verified_files": 1041}, "rolling": {"completed": 7, "overlaps": 2, "probes": 7, "worst_probe_ns": 89114125}, "upgrade": {"guarded_upgrade": 1, "prior_client": 1, "rollback_verified": 1}, "wire": {"conflicts": 1, "precommit_rows": 0, "recovered": 1}}, "status": "passed"}
~~~

## Additional controls

Baseline synchronous replication, commit uncertainty and guarded upgrade rehearsals. Selected output below. The aggregate also exercises a guarded upgrade and prior-client rollback using four ordered completion markers after successful stages.

~~~text
synchronous streaming confirmed, standby refused admission
former primary refused admission: UNSAFE_SOCKET
3/3 receipts reconciled after 0.279s
3/3 results, stale write refused after 3.154s
both servers stopped
new submission: COMMIT_UNCONFIRMED, one local row
offline replay: COMMIT_UNCONFIRMED, history unchanged
online replay: original receipt and history on both servers
one eligible task, one verified result
both servers stopped
Baseline queued legacy work without guarded tables
Repeated install, paused, approved, dispatched once and retired plan
Previous client recovered identical receipt and completed pending work
Guarded status unchanged after rollback and new admission refused
~~~

## Checks

The counts overlap. The focused rehearsal and workflow tests, evidence gates and the durable CI test selection ran locally. The durable job used an isolated cluster, a loopback NATS instance and the Harness drill. The Core tree passed Black, isort, Flake8, mypy, license checks and Bandit at medium severity. Changed Python files passed formatting, lint and types.

~~~text
66 passed in 0.24s
44 passed in 4.60s
968 passed in 39.81s
durable: 968 distinct passing tests
All 226 files have proper license headers
All done! ✨ 🍰 ✨
226 files would be left unchanged.
0
Success: no issues found in 226 source files
CHECKS_OK
Success: no issues found in 13 source files
Distribution secret scan clean for wheel and source archive.
No broken requirements found.
96 passed in 3.69s
applications: 96 distinct passing tests
ℹ tests 105
ℹ pass 105
ℹ fail 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ tests 5
ℹ pass 5
ℹ fail 0
Designer browser walk passed
Ran 94 tests in 1.502s

OK
waiting for server to shut down.... done
server stopped
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
~~~

The Web tests used a separate socket-only cluster with MAPLE_TEST_WEB_PG enabled. The wheel and source archive were built offline. A separate Bandit scan of changed tools reported seven medium findings. Six flag literal /tmp paths, including the rolling child check and the private mkdtemp call. The directories are randomly allocated with owner-only permissions. The remaining B314 finding is the existing local JUnit parser. Use only locally generated test evidence. No findings were suppressed. Current dependency advisory checks remain outstanding.

## Final Core run

Clean archive of 9cf790c, Python pytest with addopts cleared, MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL enabled and loopback NATS. The existing pytest-asyncio default fixture loop scope warning remains.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5614 passed, 7 skipped, 5 subtests passed in 300.59s (0:05:00)
~~~
