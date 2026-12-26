# G5 privacy review of distributed governance

**PASS for synthetic local qualification only.** The Compliance Officer reviewed
`f2bbee5..cb89312` against the Phase 10 brief, plan and ADR 228. No blocking
privacy finding for that scope. No production processing or deployment was tested.

## Data inventory and retention

- Each listener holds issuer, external subject and client mappings to canonical
  subject and client in memory for authentication. Replace the verifier configuration
  on every node to remove a binding. The live reviewer receives canonical permission
  details for assignment checks. Simulation uses a supplied assignment in memory.
- The dedicated tenant database stores current grants and routes for authorization.
  Restricted listeners can read these identifiers. Grant expiry ends access.
  The owner must republish without obsolete entries to remove them from current
  state. The tests exercise replacement with an empty policy.
- Central decision rows contain only version, configured node alias, outcome
  and timestamp. Reports aggregate retained counts per node. Operators must
  assign opaque aliases because syntax checks alone cannot ensure anonymity.
  Reports exclude expired rows. Acknowledgements and scheduled owner maintenance
  purge them. The PostgreSQL test ages a row beyond 60 seconds, checks exclusion,
  then verifies one deletion and zero on repeat. Runtime report and maintenance
  access fail as required. Local journals retain Phase 9 pseudonyms and have
  independent retention and maintenance.
- The diff adds no application logging of identity or request data, hosted
  identity provider, dependency or license change. Operators control database
  logging, replicas and backups. No live third-party processing was exercised.

Before processing real identities, the operator must document purpose-specific
lawful basis and residency, set removal deadlines for stale grants and mappings,
schedule both cleanup jobs, and verify deletion across configurations, logs,
replicas and backups. Synthetic tests provide no assurance about those systems.

## Local evidence

Ran the following with disposable PostgreSQL enabled. Pytest also emitted a
deprecation warning about the unset asyncio fixture loop scope.

```text
$ python -m pytest -q -p no:cacheprovider tests/durable/test_policy_authority.py tests/security/test_federated_tokens.py tests/security/test_distributed_policy.py
============================== 35 passed in 3.43s ==============================
$ python -m pytest -q -p no:cacheprovider --no-cov tests/security/test_governance_journal.py
============================== 7 passed in 0.04s ===============================
```
