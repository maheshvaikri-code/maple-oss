# G4 code review • Studio identity hardening

Code Reviewer · 2026-12-26 · `feee221..c322963`

Reviewed the [brief](../briefs/studio-hardening.md), [plan](../plans/studio-hardening.md) and [ADR 233](../adr/233-studio-hardening.md). The review covered PostgreSQL locking and rollback, session rechecks, approval lifecycle and UI, retention, recovery, SCIM discovery, the managed OIDC lab and CI wiring. The scope is a bounded synthetic lab with trusted processes, independent profile custody and a separately retained latest checkpoint.

## Findings

| Severity | Location | Observation and requested change | Status |
|---|---|---|---|
| Major | `tools/studio/directory.js`, approvalsView and `tools/studio/directory.css` | The inbox and confirmation collapse repeated spaces in accepted PostgreSQL logins and role names. Preserve whitespace so an administrator can distinguish the exact assignment. Cover it in the browser test. | Fixed at `e963db7` |
| Major | `tools/_studio_shared.py`, _locked and `tools/_studio_scim.py`, Scim.handle | SCIM reports database unavailability as invalid client input. Distinguish unavailable storage from input errors and return 503. Exercise a valid request before and during an outage. | Fixed at `1a60de9` |
| Major | Operator documentation and CHANGELOG | The reviewed revision lacks the procedure for retention, checkpoint custody and recovery required by brief item 2. Include the access reset and trusted freshness assumption. | Fixed at `c322963` |

## Initial checks at d63ea4c

Targeted tests with the local Python 3.12 environment and private PostgreSQL tools.

```text
$ python -m pytest -q tests/test_studio_{shared,approvals,scim}.py
============================== 17 passed in 4.65s ==============================
```

In Chrome I rendered the actual approvalsView with both Studio stylesheets and read the requested login via innerText. The input was `"ops  team"`. Actual JSON output follows.

```text
"ops team"
```

I called Scim.handle with GET /scim/v2/ServiceProviderConfig before and after disallowing connections to a disposable test database from a second database in the same isolated cluster. The HTTP status and SCIM error type were as follows.

```text
200
400 invalidValue
```

## Recheck through c322963

I repeated the same Chrome and outage probes. The requested login retained both spaces and the outage returned a service error. I also reviewed the new [guide](../studio-hardening.md), including the stop-writes procedure, latest witness requirement, post-recovery reconciliation and logical erasure limits, and checked the README and changelog.

```text
"ops  team"
200
503
```

The following targeted reruns include the new regression assertions. Pytest also warned that asyncio_default_fixture_loop_scope is unset.

```text
$ python -m pytest -q -o addopts= tests/test_studio_{shared,approvals,scim}.py
.................                                                        [100%]
17 passed in 1.22s
$ node apps/maple-web/tests/studio-directory.mjs --shared
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
```

## Verdict

G4 passed for the synthetic scope. No open findings. Full regression and security qualification remain separate checks.
