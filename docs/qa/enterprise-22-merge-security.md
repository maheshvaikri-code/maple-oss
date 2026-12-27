# Enterprise 22 merge council security review

[ROLE: Security Reviewer] · G5 · 2026-12-27

**PASS for branch pushes and source merge to main at 50ec8d7 against 655a67f**, subject to the council and required hosted checks. No open security veto identified for this interval. No approval for tags, publishing, deployment, real identities, remote workers or production workloads.

## Scope and evidence

All local heads at review were reachable from the candidate. `git branch --no-merged 50ec8d7` returned no lines. The interval covers 255 commits. I ran `python3 tools/check_secrets.py --base "$(git rev-parse 655a67f)"`, then checked tracked and nonignored working files with the same byte patterns. A separate grep for HTTP or PostgreSQL URLs containing username and password in the outgoing log and patches counted zero matches. These are targeted checks. Gitleaks was unavailable.

```text
Secret scan clean across 255 commit(s).
2578 0
```

I reviewed the publication triggers. Branch pushes do not trigger the v* tag release flow or the release, manual and reusable publish entry points. The security job uses read access, disables checkout credential persistence and passes event SHAs through quoted variables. Both packaging paths add distribution inspection. The earlier [supply-chain veto](supply-chain-security.md) was cleared after the alternate npm lock and malformed Bandit count fixes.

This review uses the phase security reports for individual changes. I sampled privilege boundaries across [federation](enterprise-identity-security.md), [Studio identity](studio-identity-security.md) and [lifecycle](studio-lifecycle-security.md). Federation selects a pinned issuer and maps verified claims. Studio checks local origin, request size, depth, session and role. OIDC checks nonce, identity, issuer, audience and MFA against a pinned key. Arithmetic workers accept bounded integers and fixed operations via stdin with a fixed interpreter command. Process isolation assumes trusted hosts. Protect the local bootstrap console and retained ledger and backup data. Synthetic lab restrictions remain in force.

Using Python 3.12 I ran `python -B -m pytest -p no:cacheprovider -q -o addopts= tests/test_{studio_auth,studio_oidc,studio_control,studio_residents,management_studio,check_secrets,python_reports}.py`, pip check and `python -B -m bandit -q -r maple -ll`. Pytest warned about the unset asyncio fixture loop scope. Output excerpts follow.

```text
112 passed in 4.83s
No broken requirements found.
Bandit medium/high exit 0
```

The durable CI lock adds PyJWT 2.15.1 from the existing security extra. The [phase audit](studio-lifecycle-security.md) reports `No known vulnerabilities found` against cached responses. My pip-audit rerun could not import cachecontrol.controller. I independently decoded the local pip-audit response cache and matched normalized package names and exact versions against the lock. Output shows pin count, matches, missing pins, response dates and vulnerability IDs.

```text
24 24 set() {'Fri, 25 Dec 2026'} []
```

This evidence excludes newer advisories and other environments. Require the hosted Python and Web advisory checks before merge. The existing lock lacks artifact hashes. No remote actions taken.

## G5 follow-up through 0fae8e0

**PASS for the same branch and merge scope.** Reviewed 50ec8d7..0fae8e0. Private storage rejects non-POSIX platforms before inspecting metadata, creating credentials or reading them. Resident setup refuses before roster access or process launch. No dependency or publication workflow change. Existing POSIX dispatch and orchestration tests remain present. Comparing test function ASTs found only the orchestration CLI test changed among the original functions in those two modules. It retains malformed-input and redaction checks before the platform branch.

I reran the outgoing secret scan with the full 50ec8d7 base and Python 3.12 pytest on Studio control, dispatch, orchestration, residents, workers and both lifecycle credential tests. This local POSIX run includes simulated Windows credential and resident refusal. Native Windows coverage still needs hosted evidence. Pytest warned about unset asyncio fixture loop scope.

```text
Secret scan clean across 5 commit(s).
54 passed in 2.85s
```

## PR 33 security review of c718c50..97c3ed8

**PASS for source merge subject to required hosted checks and council approval.** Reviewed all four commits. The supplied pre-fix job logs show Windows 161319787069 failing partial body expiry, authority refusal and private directory setup, Linux 3.10 job 161319787079 failing four SCIM cases, and Linux 3.12 job 161319787066 missing initdb.

The listener caps each read at 64 KiB and limits the socket timeout to the remaining absolute deadline or shorter idle timeout. It restores the timeout and checks expiry again before accepting input. Only empty SCIM queries bypass strict parsing. Nonempty fields retain count, encoding, duplicate and name validation. Windows tests require refusal without disk writes, and failover still checks receipt mismatch before promotion. POSIX approval and reconciliation checks remain. CI installs PostgreSQL 17 using fixed package names and runner-controlled paths and enables the existing durable extra. Linux setup requires elevated package installation on the disposable runner. No new publication trigger, user-controlled shell interpolation or dependency declaration.

I ran the outgoing scanner with the full c718c50 base, Python 3.12 pytest with cache disabled and empty addopts on all five modified test modules, and Bandit at medium or higher on both changed Python implementation files. Pytest warned about unset asyncio fixture loop scope.

```text
Secret scan clean across 4 commit(s).
32 passed in 1.70s
Bandit medium/high exit 0
```

These local results exclude native Windows, Linux 3.10 and hosted package provisioning. Require fresh matrix results for those environments. The original deployment and publication exclusions remain.
