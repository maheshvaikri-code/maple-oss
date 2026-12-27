# Studio hardening G5 security and privacy review

Reviewed `feee221..d63ea4c` against the Phase 15 brief and ADR 233. **Pass for local synthetic qualification only.** No blocking findings within that scope. No real identities, external provider, live site, or release approval.

## Security reviewer

The assets are directory grants, operator sessions, audit history and recovery material. Reviewed the administrative HTTP boundary, SCIM projection, PostgreSQL transactions, backup files and approval rendering for unauthorized grants, stale state and credential disclosure.

- The service derives the actor from the local MFA profile. Under the row lock it checks version, deciding actor and deadline, consumes the decision and writes the resulting change together. One profile per independent custodian is essential. Distinct profile names alone cannot prove separate human control.
- SCIM discovery uses the existing authenticated listener. Its projection excludes grants and credentials. Suspension closes sessions but retains approved assignments. Reactivation permits fresh authentication under those assignments. Remove the assignment or retire the user for permanent offboarding.
- SQL data is parameterized, approval details use DOM text, and file reads check ownership, permissions, type, link count and size. The shared image is bounded at 16 MiB and authenticated before deserialization. PostgreSQL is trusted for freshness. Denied access and unavailable storage fail closed for managed operations.
- A checkpoint covers the **exact** image, including audit history. A later legitimate write can also cause a mismatch. Quiesce writers for comparison. Recovery to an empty destination relies on the latest independently protected checkpoint. An older authentic backup paired with its own older witness cannot establish freshness. Recovery closes stored sessions, clears pending approvals and removes login and role assignments. Stop old processes and control local administrator profiles separately.

## Compliance officer

Synthetic users and team labels, workspaces, memberships, login mappings, session references, approval commands and named audit actors remain within the lab and its protected copies. Browser projections are role-specific. The local test issuer supplies operator authentication. No new vendor or dependency. No basis for real personal data processing assessed.

Pruning uses the supplied day threshold for retirement and session expiry. Referenced users wait for session deletion. Expired requests are filtered and removed on maintenance or successful edits. Tests exercised deletion and checked that a retired alias disappeared from the next exported image. This is logical removal only. Audit actor labels and opaque references persist. Old backups, PostgreSQL history and local profiles need separate access and disposal controls. The image tag authenticates content without encrypting it. Keep the lab on trusted hosts and stop before capacity is exhausted. Require a retention decision for all copies before any real use.

## Local evidence

Selected tests used the private PostgreSQL fixture. The summary below excludes the coverage table and an existing pytest-asyncio fixture loop scope deprecation warning.

```text
$ python -m pytest -q -p no:cacheprovider tests/test_studio_{shared,approvals,scim,identity,oidc}.py
============================== 67 passed in 6.88s ==============================
$ python tools/check_secrets.py --base $(git rev-parse feee221)
Secret scan clean across 5 commit(s).
$ python -m pip check
No broken requirements found.
```

Applied `tools.check_secrets.has_secret` to regular tracked and nonignored untracked files excluding symlinks.

```text
Working tree matches: 0
```

Ran pip-audit with `-r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off` using an in-memory requests adapter reading cached PyPI responses with socket connections disabled. All 24 pins were covered. The existing lock lacks artifact hashes. Refresh advisories before release.

```text
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
24 {'Fri, 25 Dec 2026'}
```

## Post-review verification

**G5 security and privacy pass reaffirmed for local synthetic use through `c322963`.** Reviewed `d63ea4c..c322963`. DirectoryUnavailable responses omit internal details. The SCIM outage regression covers both resource and discovery reads. Existing managed session checks still deny access on storage failure. The CSS and browser assertions preserve internal login spaces on both approval surfaces. Inspected both screenshots and the operator guide. Only synthetic labels and grant details were visible, with no authentication secrets. No new dependencies, stores or transfers. The original scope and limitations remain in effect.

```text
$ python tools/check_secrets.py --base $(git rev-parse feee221)
Secret scan clean across 8 commit(s).
```

Repeated the working tree scan described above and ran focused tests. The pytest-asyncio deprecation warning remains.

```text
Working tree matches: 0
$ python -m pytest -q -o addopts='' -p no:cacheprovider tests/test_management_studio.py tests/test_studio_{shared,scim,identity}.py
........................                                                 [100%]
24 passed in 3.05s
```
