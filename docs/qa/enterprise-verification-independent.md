# Independent G5 QA · enterprise verification

**Initial verdict — return to G3** for installed report validation on `6be6be4850d5dd2771390d9cad2c35ba6b1b08b5`, compared with `11c3622b`. The plan and ADR 249 specify physical cold recovery. This local QA exercise excludes hosted CI, Docker, kind and the deferred soak. Security and full-suite results are recorded separately.

## Local evidence

```text
Python 3.12.16
pg_ctl (PostgreSQL) 17.12
$ MAPLE_TEST_POSTGRES=1 python -m pytest -o addopts= -q tests/test_enterprise_{access,restore,load,installation}.py
...........................................                              [100%]
43 passed in 3.10s
$ python -m tools._enterprise_access
{"audit_events": 15, "live_sessions": 1, "logins": 4, "refusals": 6, "stale_conflicts": 1}
$ python -m tools._enterprise_restore
{"recovered_rows": 3, "recovery_ns": 322822875, "tamper_refusals": 1, "writes_verified": 1}
$ python -m tools._enterprise_load --runs 10000 --workers 16
{"elapsed_ns": 381242541, "p50_ns": 36541, "p95_ns": 41917, "p99_ns": 68000, "platform": "darwin", "python": "cpython-3.12", "runs": 10000, "workers": 16, "workflows_per_second": 26230.02137633953, "workload": "tenant-invoices-v1"}
```

pytest-asyncio emitted a deprecation warning for unset asyncio_default_fixture_loop_scope. Timings reflect a shared local host under load.

| Criterion | Exercised boundaries | Result |
|---|---|---|
| Sessions | Concurrent runs, two clients, stale revision, revocation, suspension, peer survival, missing audit event, incorrect admission and storage error | Pass |
| Recovery | Offline copy, real write and readback, changed row with same count, hostile inherited PGHOST, changed bytes, links, size cap, cleanup | Pass |
| Load | Missing, duplicated and reordered outcomes, wrong tenant and amount, 20% thresholds, negative and zero CLI bounds, oversized and malformed baseline | Pass |
| Installation | Static Job and Dockerfile restrictions, refusal outside hosted CI, injected doctor reports | Failed on two report mutations |

Additional local probes printed module, first option, stdin size, exit code, stdout and stderr. The final four rows show actual run and worker counts with a space-padded baseline.

```text
restore --path 0 2 b'' b''
load --compare 13 1 b'' b'Load verification failed.\n'
load --compare 4097 1 b'' b'Load verification failed.\n'
load --workers 0 1 b'' b'Load verification failed.\n'
load --runs 0 1 b'' b'Load verification failed.\n'
100 2 4095/4096 accepted, 4097 refused
101 3 4095/4096 accepted, 4097 refused
9999 15 4095/4096 accepted, 4097 refused
10000 16 4095/4096 accepted, 4097 refused
```

## QA-1 · High · installed checks can pass without required evidence

Load tests/installation/smoke.py with runpy.run_path. Substitute the expected UID/GID, read-only root flag, package location and version. Use the actual local doctor report and real graph. In separate runs set status to FAILURE or rename checks.execution to unrelated. Both should refuse before emitting a report. Both returned normally.

```json
{"doctor": {"checks": {"core": true, "evaluation": true, "events": true, "execution": true, "interop": true, "retrieval": true, "server": true, "sessions": true}, "network": false, "ready": true, "status": "FAILURE", "version": "2.2.0"}, "steps": ["start", "finish"]}
{"doctor": {"checks": {"core": true, "evaluation": true, "events": true, "interop": true, "retrieval": true, "server": true, "sessions": true, "unrelated": true}, "network": false, "ready": true, "status": "SUCCESS", "version": "2.2.0"}, "steps": ["start", "finish"]}
```

Require SUCCESS and all eight named checks with literal boolean success. Add regression cases for both mutations and reverify before approval.

## Final verdict — PASS for focused local G5 QA

**QA-1 resolved and reverified at `d5937b1a87bb25787060faa5c9346adbffc0c0c1`.** The new test_installed_report_contract covers the failed status, replaced execution check, non-boolean success, unexpected fields and invalid runtime metadata. I repeated both original probes against main() and included a valid control. Both invalid reports now fail without emitting output. The control completes both graph steps.

```text
$ MAPLE_TEST_POSTGRES=1 python -m pytest -o addopts= -q tests/test_enterprise_{access,restore,load,installation}.py
............................................                             [100%]
44 passed in 3.09s
status installed runtime check failed stdout empty
missing installed runtime check failed stdout empty
control {"doctor": {"checks": {"core": true, "evaluation": true, "events": true, "execution": true, "interop": true, "retrieval": true, "server": true, "sessions": true}, "network": false, "ready": true, "status": "SUCCESS", "version": "2.2.0"}, "steps": ["start", "finish"]}
```

The same pytest-asyncio deprecation warning appeared. Merge still requires separate full regression, hosted container execution and council evidence.
