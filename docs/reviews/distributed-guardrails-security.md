# G5 security review of guarded distributed execution

Security Reviewer · 2026-12-25 · [Brief](../briefs/distributed-guardrails.md) · [ADR 214](../adr/214-distributed-guardrails.md)

## Verdict

**Signed off for private development through 131c9fe.** The veto at 390aac1 is closed. Worker registration could expire while dispatch waited for the reviewer grant lock. In 131c9fe, a locked reviewer row now causes a fresh approval request without dispatch. After taking the shared lock, SQL rechecks registration, approval expiry and lease expiry before consuming approval and recording intent. Reviewed the held-row regression in `test_guarded.py` and its assertion that no handler ran.

## Threats and controls

- Checkpoints and approval decisions protect business state and external effects. Untrusted submitters supply typed inputs. The trust boundary requires dedicated logins and host-controlled workers, policy, effect declarations and handlers. A worker with a database capability is trusted to run the evaluator and report a faithful checkpoint.
- Reviewed bound SQL parameters, fixed definer search path, owner-only tables, workspace and session checks, typed graph admission, bounded JSON bodies, registry fencing, plan retirement and protected status. No new dynamic SQL, shell execution, executable deserialization or transport overrides. Event evidence must be a non-sensitive reference.
- The initial range `3a23e05..eaa1cb7` let an unused approval survive grant removal. Commit `390aac1` locks and verifies the issuing grant at consumption. It also samples claim time once and excludes outstanding intents from reclamation. Expired effects require reconciliation. Retirement cannot recall a dispatched action.
- The working tree scan for private keys, credential URLs, provider tokens and literal credentials flagged four existing sample or test files. Manual inspection found example credentials only. The outgoing patch history through eaa1cb7 had zero pattern hits. The additional SQL and test diff through 131c9fe contains no credentials. This was a local pattern scan.

## Evidence

No dependency or lockfile changes. Supplied historical main CI log, pip-audit excerpt for the unchanged dependency set. No fresh network audit or database runs by this reviewer. Database execution belongs to QA.

```text
2026-12-26T01:46:09.5603747Z No known vulnerabilities found
2026-12-26T01:46:10.3779469Z No known vulnerabilities found
```

Non-database checks at eaa1cb7 covered authority failures, exception redaction, admission, visit binding and fork approval isolation.

```text
$ python -m pytest -q -o addopts='' -p no:cacheprovider tests/durable/test_guard_step.py tests/durable/test_guarded_plan.py
.....................................                                    [100%]
37 passed in 0.04s
```
