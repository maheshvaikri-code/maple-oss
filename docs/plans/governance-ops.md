# Phase 11 • Internal contracts

All Python imports internal. No new dependencies. Use existing Phase 10
Database, PolicyAuthority, Grant and Rule. One dedicated database per tenant.

1. Database Engineer owns maple/security/_policy_changes.py and
   tests/durable/test_policy_changes.py. PolicyChanges(db: Database, *, tenant: str).
   Owner install(*, retention_seconds: int = 86400) after authority.install,
   assign(user: str, *, reviewer: bool) grants restricted login either author
   or reviewer privileges. Both can current() returning (version, grants, rules)
   and inspect(change: str) returning (author: str, base_version: int, grants:
   tuple[Grant,...], rules: tuple[Rule,...], status: str). Author propose(*,
   expected_version: int, grants: tuple[Grant,...], rules: tuple[Rule,...]) -> str
   opaque unique change ID. Reviewer decide(change: str, *, approve: bool) -> None.
   Use session_user independent identities. Immutable proposals, atomic publication
   of exact reviewed content, replay and stale refusal, status pending, approved
   or rejected, bounded expiry and owner maintain() -> int. Protect DB via
   security definer grants. Test criterion 1 with isolated databases.
2. Backend Engineer owns maple/security/_policy_watch.py and
   tests/security/test_policy_watch.py. Define frozen Snapshot(tenant: str,
   version: int, grants: tuple[Grant,...], rules: tuple[Rule,...]). Functions
   load(path: Path) -> Snapshot strict JSON with exact fields as dataclasses,
   nested arrays, duplicate and malformed field rejection, bounded input.
   compare(before: Snapshot, after: Snapshot) -> dict with exact human-readable
   additions/removals JSON ready, same tenant. offboard(snapshot: Snapshot,
   subject: str) -> Snapshot removes all subject grants, retains version and
   rules. dashboard(authority: PolicyAuthority, expected: Snapshot) -> dict
   JSON compatible, redacted with at least drift: bool, version: int,
   expired_grants: int and per-node allow/deny counts. Compare content and
   version even at equal versions, reject mismatched tenants, propagate outages.
   Cover criteria 2–3 with unit tests. No database changes.
3. SRE owns tools/governance_recovery.py and tests/durable/test_governance_recovery.py.
   Implement criterion 4 real disposable local PostgreSQL failover rehearsal
   using existing drill infrastructure, preserving tenant grants, revocation,
   decision counts, refusal of stale ack and resumed authorization. Provide
   python -m tools.governance_recovery command with redacted JSON and test in
   durable CI, use existing skip pattern for opt-in. Never use real infrastructure.
4. Integrator owns terminal tooling, integrated lifecycle tests, multi-host
   client measurements, CI and operator guidance. Local disposable labs only.
   Roll back via reviewed change with a newer version. Never downgrade the
   current version, or automatically fall back to a stale writer.
