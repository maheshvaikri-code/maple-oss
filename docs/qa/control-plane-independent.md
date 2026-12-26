# Phase 10 independent QA at cb89312

**Targeted QA passed** for f2bbee5..cb89312. The full regression run and security verdict belong to the central G5 record. This review covered local qualification only.

## Execution

Python 3.12.16, disposable PostgreSQL lab enabled, local HTTPS. Ran twice in the supplied lab environment.

```sh
python -m pytest -o addopts= -q tests/autonomy/test_federated_listener.py \
  tests/durable/test_policy_{authority,nodes}.py \
  tests/security/test_{distributed_policy,federated_tokens}.py \
  tests/test_engineering_evidence.py
```

Observed summary lines, in order

```text
73 passed in 5.90s
73 passed in 5.80s
```

Both runs emitted a pytest-asyncio deprecation warning about the unset asyncio_default_fixture_loop_scope option. No failures or skips.

## Acceptance and boundary checks

| Brief | Executed checks and observed result |
|---|---|
| 1 | Two simultaneous publications yielded version 1 and one conflict. Foreign tenant, stale acknowledgement and runtime publication failed. Two running processes each recorded versions 1 and 2 and denied after revocation. |
| 2 | One of two concurrent admissions fit capacity 1. Reports excluded aged evidence before maintenance and counted one allow and one denial per process in the node test. Journal failure, disconnected authority and expiry at acknowledgement denied admission. Schema inspection confirmed the central decisions table holds only version, node, allowed and recorded. No database log or backup inspection. |
| 3 | Six simulation cases agreed with live evaluation, including missing assignment, self-review, insufficient clearance and expiry. The test observed no journal entries or calls to the configured mock providers during simulation. |
| 4 | Two issuers sharing a key ID mapped to distinct canonical identities. Wrong peer, unknown subject or client, duplicate issuer, expired token and revoked token failed. Rotating one verifier preserved the other. |
| 5 | Loopback HTTPS returned 401 for an unmapped principal, 403 with approval pending after policy withdrawal and 200 after restoration. HTTPS used a simulated authority. The separate process test used PostgreSQL. Evidence checker tests rejected incomplete and conflicting reports. |

Compared collected pytest names in the five new control modules with the two CI profiles' required case sets. Local comparison output

```text
governance 32 missing set()
durable 5 missing set()
ungated set()
```

No targeted defect reproduced. Hosted CI and a combined HTTPS plus live database deployment were outside this run.
