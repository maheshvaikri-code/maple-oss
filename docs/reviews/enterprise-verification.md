# G4 code review · Enterprise verification

Code Reviewer · 28 December 2026 · 11c3622b..d5937b1a · Class L · enterprise and startup profiles active

Reviewed the [brief](../briefs/enterprise-verification.md), [amended plan](../plans/enterprise-verification.md) and [ADR 249](../adr/249-enterprise-operations.md).

## Verdict

**PASS at d5937b1a.** The original blocker is resolved. No other blockers or major findings remain.

The new validator checks the exact report fields, SUCCESS status, installed version, offline readiness, eight named checks and strictly boolean results. Regression tests independently exercise each bad report. Repeating the original runpy probe at d5937b1a rejected the combined fault before graph execution.

~~~text
  File "tests/installation/smoke.py", line 38, in verify
    raise RuntimeError("installed runtime check failed")
RuntimeError: installed runtime check failed
~~~

~~~text
$ PYTHONDONTWRITEBYTECODE=1 MAPLE_TEST_POSTGRES=1 python -m pytest -p no:cacheprovider -o addopts= -q tests/test_enterprise_{installation,access,load,restore}.py
............................................                             [100%]
44 passed in 3.14s
~~~

The same pytest-asyncio deprecation warning appeared on recheck.

## Original finding at 6be6be48

Return to build. One open blocker.

**[BLOCKER] tests/installation/smoke.py lines 25–30** accepts a failed doctor status and counts eight arbitrary truthy checks. A replacement check can mask a missing required capability. Both containers execute the same script, so byte equality permits identical bad reports. Require SUCCESS, membership of the eight expected check names, and boolean true for each result. Cover each refusal independently.

## Evidence

I invoked smoke.main via runpy with simulated container privilege, installation path and version inputs. I set the real doctor report status to ERROR, removed execution and added unrelated=True. The function returned normally and printed this output.

~~~json
{"doctor": {"checks": {"core": true, "evaluation": true, "events": true, "interop": true, "retrieval": true, "server": true, "sessions": true, "unrelated": true}, "network": false, "ready": true, "status": "ERROR", "version": "2.2.0"}, "steps": ["start", "finish"]}
~~~

Focused local execution with PostgreSQL 17 produced this summary. Pytest also warned about the unset asyncio_default_fixture_loop_scope.

~~~text
$ PYTHONDONTWRITEBYTECODE=1 MAPLE_TEST_POSTGRES=1 python -m pytest -p no:cacheprovider -o addopts= -q tests/test_enterprise_{installation,access,load,restore}.py
...........................................                              [100%]
43 passed in 3.20s
~~~

## Scope

Checked the independent clients and exact audit sequence, stopped source and file manifest, recovery row comparisons and write, load result oracle and integer regression boundaries. Reviewed CI selection, job restrictions, docs and changelog. The gateway report describes a separate earlier exercise. This review did not run Docker, Kubernetes, hosted CI, a soak or the full suite.
