# Phase 11 security review

**Local qualification approved. Release sign-off pending.** The Security
Reviewer found no blocking implementation issue in `945838c..e010fde` against
the governance operations brief, plan and ADR 229. This local review excludes
external advisory queries and remote execution. No dependency manifest or
lockfile changed. Run the strict pip-audit workflow and disposition findings
before release. The installed-package check below only checks compatibility.

## Decisions and trust boundaries

- Restricted logins are provisioned by a trusted owner. Session identity and
  role checks apply inside the database even when function privileges are
  inherited. The approver must differ from the recorded author by role OID
  and name. Separate people, owner controls and ending active sessions on
  offboarding remain operational requirements.
- Definer routines fix the search path and qualify policy tables. SQL values
  use binds. Interpolation is limited to validated quoted logins, fixed
  function names and bounded integer retention. Immutable proposal data,
  a pending-row lock, version predicate and expiry check share a transaction
  on approval. The console confirmation identifies content and confers no
  privileges.
- Draft parsing caps input and rejects duplicate keys and malformed records.
  Keep snapshot, diff and inspect output private. The dashboard exposes
  aggregate activity and node names, so use opaque names and restrict access.
  Protect the expected baseline independently. Schedule expiry cleanup and
  monitor proposal volume since retention alone cannot bound peak storage.
- The recovery drill uses disposable local servers and a fresh journal key.
  Bandit flagged the fixed parent directory at tools/governance_recovery.py
  line 112. This is a false positive in the qualified lab. TemporaryDirectory
  atomically creates a randomized private directory in a sticky parent.
  A local mode check returned the parent and child permissions shown below.
  No scanner suppression or waiver was added.
- The cross-host record describes synthetic traffic over pinned SSH. This
  review inspected the record only. Full regression belongs to the QA report.

## Local evidence

The focused run used disposable PostgreSQL and emitted the existing
pytest-asyncio configuration warning. Selected output follows.

~~~text
$ python tools/check_secrets.py --base $(git rev-parse 945838c)
Secret scan clean across 8 commit(s).
$ python -m pytest -q tests/durable/test_policy_changes.py tests/security/test_policy_watch.py tests/durable/test_governance_console.py
============================== 36 passed in 4.33s ==============================
$ python -m pip check
No broken requirements found.
$ python -m bandit -q maple/security/{_policy_changes,_policy_watch}.py tools/{governance_console,governance_recovery}.py
>> Issue: [B108:hardcoded_tmp_directory] Probable insecure usage of temp file/directory.
   Severity: Medium   Confidence: Medium
bandit=1
~~~

The mode probe and a working-tree scan using tools.check_secrets.has_secret
over tracked and non-ignored untracked files returned

~~~text
0o1777 0o700
0 credential pattern matches
~~~
