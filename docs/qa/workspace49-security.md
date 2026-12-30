# Phase 49 · G5 security review

**Approved for the private synthetic lab through `8bb8d9df`.** Scope covers the synthetic local lab in the [brief](../briefs/workspace49.md) and [ADR 262](../adr/262-workspace-enterprise.md).

## S1 · Resolved in 3d57d508

At `b250b192` in `tools/workspace.py`, `_Handler._post` resolves the account before reading the body. The session can expire or be revoked during that read. Dispatch then uses the saved account even for a review decision. The gateway now revalidates after decoding, before each specialist and after execution. The regression checks HTTP 403 and absence of saved work when revocation occurs during decoding or specialist execution. Logout also has separate HTTP coverage. These checks do not cancel a transaction that has already started.

## Boundaries inspected

- Workspace binds to loopback and requires an exact host. Login requires same-origin requests. The callback serves public HTML with no referrer and no caching. The Studio verifier checks the signed token, issuer, audience, subject, nonce and MFA. State is single-use. The gateway pins one provider and unique account assignments, disables launch keys in SSO mode and caps bearer lifetime and count.
- A trusted operator receives all launch capabilities on stdout. Keep the terminal private. Use identical identity settings on all gateways sharing the database. The first enterprise gateway pins the login mode and assignments in the dedicated database. The operator controls first use and database ownership. Each gateway owns its sessions. Studio retains separate tenant-specific reader and writer keys.
- Workspace derives tenant and role on the server. The reviewer projection excludes private drafts and prior turns. PostgreSQL statements use bound parameters, and the tenant lock protects revision checks and budget admission. The expiring lease fences stale results. Studio exposes aggregate usage and event metadata. Only the writer listener accepts budget revisions.
- The gateway bounds JSON size and depth, validates attachment bytes and limits agent inputs. A document can supply a stored excerpt. The optional loopback inventory command sends one constrained item to an operator-trusted server. It cannot run arbitrary discovered operations. Browser components render text through DOM text and value properties. The client keeps the bearer in memory and rejects redirects. No new dynamic execution, unsafe deserialization or TLS bypass found.

## Evidence at b250b192

```text
$ python tools/check_secrets.py --base "$(git rev-parse fea7e6c8)"
Secret scan clean across 7 commit(s).
$ git diff --name-only fea7e6c8..b250b192 -- '*.py' | xargs bandit -ll -q && echo "Bandit OK"
Bandit OK
$ python -m pytest -o addopts= -q tests/test_workspace_{identity,agents}.py
.......................                                                  [100%]
23 passed in 0.12s
$ python -m pytest -o addopts= -q tests/test_workspace_enterprise.py
...                                                                      [100%]
3 passed in 4.39s
$ python -m pip check
No broken requirements found.
$ (cd apps/maple-web && npm audit --offline --ignore-scripts)
found 0 vulnerabilities
```

The working copies of changed files were scanned with `tools.check_secrets.has_secret`.

```text
24 files, 0 possible secrets
```

Both pytest runs emitted the pytest-asyncio fixture scope deprecation warning. OIDC exchange used a synthetic test double. No dependency manifests or lockfiles changed. Local pip-audit was unavailable. Python package consistency and offline npm checks leave current advisory coverage unverified. Run security CI before external release.

## Recheck through 3d57d508

The in-progress regression against the original handler returned HTTP 200. The fixed handler passed the extended test. Studio manual refresh uses the read-only snapshot route.

```text
$ python -m pytest -o addopts= -q tests/test_workspace_enterprise.py::test_sso_gateway --tb=no
F                                                                        [100%]
=========================== short test summary info ============================
FAILED tests/test_workspace_enterprise.py::test_sso_gateway - assert 200 in (...
1 failed in 0.90s
$ python -m pytest -o addopts= -q tests/test_workspace_{enterprise,agents,identity}.py
..........................                                               [100%]
26 passed in 4.29s
$ git diff --name-only fea7e6c8 -- '*.py' | xargs bandit -ll -q && echo "Bandit OK"
Bandit OK
$ python tools/check_secrets.py --base "$(git rev-parse fea7e6c8)"
Secret scan clean across 9 commit(s).
```

## Final check through 8bb8d9df

The first gateway inserts a singleton policy using a parameterized statement. A competing startup must read the same fingerprint before opening its listener. An immutable trigger protects the row against normal edits. The integration test confirms rejection of key mode and changed assignment sets after an OIDC launch, and acceptance of another matching gateway. The revised browser keeps uncertain submissions and file references in memory and clears them on sign-out.

```text
$ python tools/check_secrets.py --base "$(git rev-parse fea7e6c8)"
Secret scan clean across 11 commit(s).
$ git diff --name-only fea7e6c8..8bb8d9df -- '*.py' | xargs bandit -ll -q && echo "Bandit OK"
Bandit OK
$ python -m pytest -o addopts= -q tests/test_workspace_{enterprise,agents,identity}.py
..........................                                               [100%]
26 passed in 5.42s
```

The working copy scan again returned `24 files, 0 possible secrets`.
