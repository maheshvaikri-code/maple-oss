# Phase 10 security review

**Local qualification approved. Release sign-off pending.** The Security Reviewer
found no blocking code findings in `f2bbee5..cb89312` against the control-plane
brief, implementation plan and ADR 228. Current dependency advisories remain
unchecked in this offline review. Run the security workflow's strict pip-audit
and disposition its report before release. No exception granted.

## Boundaries checked

- An unverified token can select a configured issuer only. The bounded parser
  and pinned verifier enforce the issuer, audience, tenant, certificate,
  signature, status and lifetime before the verified subject and client are
  mapped. Keep issuer status providers separate and audit canonical aliases.
- SQL values use parameters. GRANT interpolates only a quoted, length-limited
  lowercase login after validation and privilege checks. The privileged
  acknowledgement function fixes its search path, qualifies tables, revokes
  public execution and locks the current tenant version before counting and
  inserting decisions. Keep owner credentials off listeners and restrict
  schema creation as required by the operations guide.
- Final admission requires local evidence, a matching live acknowledgement
  and a remaining grant and token lifetime. Offline simulation shares the
  evaluator without calling live providers. Successful preflight alone conveys
  no authority to dispatch.
- Central observations contain time, version, node and decision. The current
  policy itself contains identities. Restrict policy access and backups,
  schedule idle cleanup and use opaque aliases. A trusted runtime supplies the
  alias. Counts cannot establish that a workflow action completed.
- The CI changes add required test names and modules to existing checks.
  No new dependency, remote endpoint or public facade was added.

## Local evidence

The implementation matched the reviewed revision. Full regression and
PostgreSQL qualification are tracked separately by QA. The focused pytest
run also emitted the existing pytest-asyncio loop-scope deprecation warning.

```text
$ python tools/check_secrets.py --base "$(git rev-parse f2bbee5)"
Secret scan clean across 7 commit(s).
$ python -m pytest -o addopts= -q tests/security/test_{distributed_policy,federated_tokens}.py
...............................                                          [100%]
31 passed in 0.12s
$ python -m bandit -q maple/security/{_authority,_distributed_policy,_federation,_managed_policy}.py; echo bandit=$?
bandit=0
$ python -m pip check
No broken requirements found.
```

The last command checks installed package compatibility only.
