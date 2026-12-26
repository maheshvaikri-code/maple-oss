# Phase 10 • Frozen implementation contracts

Existing Grant, Rule, AuditJournal, Identity and Review types. All new
implementation files under maple/security. No new dependencies. Public facade
subject to owner approval.

1. _authority.py defines PolicyAuthority(db: Database, *, tenant: str) and
   read-only tenant. install(*, retention_seconds: int, capacity: int = 10000)
   provisions a fresh dedicated database schema explicitly as owner, fail on
   repeat. grant_runtime(user: str) gives only runtime privileges to an existing
   restricted login. publish(*, expected_version: int, grants: tuple[Grant,...],
   rules: tuple[Rule,...]) -> int starts at expected_version=0, returns next
   version, raises on conflict or invalid input. Use _managed_policy._validate.
   current() -> tuple[int, tuple[Grant,...], tuple[Rule,...]] raises if absent.
   acknowledge(*, version: int, node: str, allowed: bool) -> bool commits only
   on matching tenant and version with capacity. False or exception on failure.
   report() -> dict[str, dict[str,int]] maps opaque node to allowed and denied
   counts for retained rows. maintain() -> int purges expired rows. Use
   Database._transaction(), bound SQL, fixed schema, no secrets or raw errors.
   Test in tests/durable/test_policy_authority.py gated MAPLE_TEST_POSTGRES=1.
   Use an isolated fresh database per test. Cover criteria 1 and 2.
2. _distributed_policy.py defines DistributedPolicy(AccessPolicy) keyword-only
   authority: PolicyAuthority, node: str, journal: AuditJournal, review as
   AccessPolicy. Pull current() each check, delegate to ManagedPolicy for
   phase 9 evidence. Acknowledge final checks and preflight denials centrally,
   never foreign tenants. Deny on errors, stale versions or token or grant
   expiry during acknowledgement. No successful preflight evidence. Also
   simulate(identity, method, path, scope, *, tenant, grants, rules,
   assignment=None) -> bool with a fixed optional Review. Use the exact same
   evaluation without writes, real provider calls or database. Cover 1–3 in
   tests/security/test_distributed_policy.py with fake authority. Use typing
   TYPE_CHECKING to avoid worker import dependency if needed.
3. _federation.py defines FederatedTokens(AccessTokens) keyword-only tenant,
   audience, issuers: dict[str,AccessTokens] keyed by exact issuer, bindings:
   dict[tuple[str,str,str],tuple[str,str]] from issuer, external subject,
   external client to canonical subject and client. Reject mismatch of verifier
   issuer, audience or tenant. Preserve pinning, scopes, token lifetime and
   active checks on selected issuer. Disable ambiguous global key replacement.
   Test criterion 4 with signed tokens in tests/security/test_federated_tokens.py.
4. Integrator owns public facade, cross-process and listener qualification,
   CI, operations and reports. Roll back policy with a higher version and
   previous content. Never fall back automatically on loss of authority.
