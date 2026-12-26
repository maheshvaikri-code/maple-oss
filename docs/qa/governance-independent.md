# Independent governance QA at d86ef3e

G5 QA Engineer · 2026-12-26 · Python 3.12.16 · Darwin arm64

**Targeted checks passed.** No defects reproduced in the cases below.
Full regression and security sign-off are separate gates owned by the integrator
and security reviewer. This run used synthetic local data and loopback HTTPS.

| Brief item | Executed checks | Observed |
| --- | --- | --- |
| 1 | Managed policy tests and all 16 clearance/classification combinations | Only sufficient clearance admitted. Split grants, stale versions, expiry during review or recording, and revoked assignments denied. One competing update succeeded. |
| 2 | Journal tests and independent key boundary probe | Rejected 31 bytes, accepted 32 and 33. Capacity held under contention. Expiry removed the oldest row at the cutoff. Drift and missing storage blocked recording. Pseudonyms survived restart and differed across tenants. |
| 3 | Three listener tests | Foreign token returned 401. Foreign policy, self-review and exhausted journal returned 403. Independent approval returned 200 and changed workflow state. |
| 4 | Report tests, evidence checker tests, local CI command and guide example | JSON matched aggregate fields only. Missing storage raised an error. CI checker recognized 27 passing cases. The documented configuration admitted the assigned reviewer. |

## Execution evidence

Used the interpreter at `/tmp/maple-durable-1223/env/bin/python` as `python`.
Both pytest runs emitted the pytest-asyncio deprecation warning about unset
`asyncio_default_fixture_loop_scope`. Summary lines follow.

```sh
python -m pytest -o addopts= -q tests/security/test_{governance_journal,governance_report,managed_policy}.py tests/autonomy/test_managed_governance.py tests/test_engineering_evidence.py
63 passed in 4.66s

report=$(mktemp)
python -m pytest -o addopts= -q tests/security/test_{governance_journal,governance_report,managed_policy}.py tests/autonomy/test_managed_governance.py --junitxml="$report"
27 passed in 0.46s
python tools/check_test_evidence.py governance "$report"
governance: 27 distinct passing tests
```

The independent Python probe opened journals with three key lengths in a
temporary directory using Unicode filenames. It ran the guide's configure
function with a synthetic independent assignment, then replaced the policy
at versions 2 through 17, asserting each decision against clearance rank.
It checked that the journal retained 17 decisions and lacked the raw token.

```text
keys 31/32/33 OK
operator example OK
16/16 clearance pairs OK
```
