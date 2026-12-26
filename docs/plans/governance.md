# Phase 9 • Frozen Python contract

Use private implementation files under maple/security, re-export through
governance.py. Standard library only beyond existing security dependencies.

* _governance_journal.py defines AuditJournal(path: Path, *, tenant: str,
  key: bytes, retention_seconds: int, capacity: int = 10000). Require 32 or
  more key bytes. Read-only tenant property. record(permission: Permission, *,
  version: int, outcome: str, classification: str, reviewed: bool) -> bool.
  Only allowed or denied, positive versions, public/internal/confidential/restricted
  or unknown. Return False on failed write. maintain() -> int counts purged rows.
  snapshot() -> tuple[AuditRecord, ...] in sequence order. Frozen AuditRecord
  fields sequence: int, timestamp: int (Unix seconds), version: int, outcome: str,
  classification: str, reviewed: bool, actor_tag: str, resource_tag: str.
  SQLite dedicated file, bind tenant/key/settings, keyed tags, reject drift,
  transactionally expire before access, never evict live records. Test item 2.
* _managed_policy.py imports AuditJournal from ._governance_journal. Frozen
  Grant(subject, client_id, role, purpose, clearance, expires_at) and
  Rule(role, method, path, scope, purpose, classification), strings except
  tuple[str,...] path and integer Unix expiry. ManagedPolicy extends AccessPolicy.
  Keyword-only constructor tenant, version (positive int), grants (tuple),
  rules (tuple), review (same callback as AccessPolicy), journal (AuditJournal).
  replace(*, version, grants, rules) -> None. Empty tuples revoke. Invalid
  configurations raise ValueError. Reject conflicting classification for a
  resource operation. Match purpose and sufficient clearance. Record in-tenant
  preflight denials and final decisions, no successful preflight events. Reviewed
  indicates an independent assignment check passed. Test item 1.
* tests/autonomy/test_managed_governance.py uses public exports with the
  existing enterprise Lab. Test item 3 including refusal on full journal.
* Integrator owns public facade, control_report(journal), aggregate tests,
  CI, operator docs and local qualification. Test item 4 and run regression,
  code, security, privacy, QA and scope reviews before local handoff.

Rollback by stopping managed admission and restoring the prior validated host
configuration. Preserve the evidence file under its retention schedule. No
migration of existing data. Never silently fall back on managed policy failure.
