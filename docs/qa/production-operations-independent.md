# Production operations independent QA

**G5 QA Engineer · 2027-01-01 · Targeted backend checks passed**

Tested the local ADR 289 working tree at HEAD `16be493b` including untracked production modules and tests, against base `3508561c`. Used Python 3.12 and disposable local PostgreSQL. The local wrapper starts a database fixture and invokes pytest with `-o addopts= -q -rs` and PostgreSQL enabled.

## Acceptance checks

| Brief | Executed evidence | Result |
| --- | --- | --- |
| 1 | Health CLI reported worker loss, queue age, lease expiry, waiting, failures and reconciliation. Tests checked exit codes 0, 1 and 2 and suppressed private content. | Pass |
| 2 | Loopback HTTP 503 test observed two successive keys and no third send after removal. Tests exercised reservation sharing and cooldown. Worker polling and elapsed waits were simulated for this test. | Pass |
| 3 | Prepared manifests twice, rejected incompatible applications and conflicting existing files. Also checked workspace bounds and collisions below. | Pass |
| 4 | Verified signed synthetic batches. Rejected stale, mismatched, malformed, regressed and over-budget evidence. | Pass |
| 5 | Exercised two PostgreSQL workspaces. Blocked out-of-order, stale, same-role and unhealthy advancement. Pausing the pilot prevented second approval until reactivation. | Pass |
| 6 | Managed listener and release desk tests covered role separation, cross-workspace input, expired token, stale revision and rollback after a concurrent grant change. | Pass |

## Regression output

~~~text
$ python /tmp/maple-production-qa/run.py tests/test_production_{health,rollout,admin,provider}.py
..................................                                       [100%]
34 passed in 6.85s
$ python /tmp/maple-production-qa/run.py tests/test_production_{health,rollout,admin,provider}.py tests/test_production_evidence.py tests/test_production_studio.py tests/test_production_gate.py
..................................................                       [100%]
50 passed in 14.20s
~~~

Both runs emitted a pytest-asyncio deprecation warning about the unset fixture loop scope. No skips. The wrapper is local to the verification host.

## Additional independent probes

Used synthetic environment tokens of the indicated lengths with Admission, then varied the production rollout test plan in fresh temporary directories, counting newly generated manifests. The plan filename was `plan.json`. Finally invoked the health CLI against a missing manifest.

~~~text
key 0 denied
key 1 accepted
key 4095 accepted
key 4096 accepted
key 4097 denied
['a', 'A'] exit 1 created 0
['plan'] exit 1 created 0
['x', '💥'] exit 1 created 0
['a', ''] exit 1 created 0
63 exit 0 created 63
64 exit 0 created 64
65 exit 1 created 0
$ python -m tools.production_health --manifest /nonexistent/pins.json invoice@r1
Check manifest, observer grant and authority installation. See docs/production-health.md.
{"alerts": ["HEALTH_UNKNOWN"]}
exit 2
~~~

No blocking defects reproduced in this scope. Browser verification, security sign-off and final candidate regression belong to separate checks. No live provider, remote deployment or soak testing was performed.
