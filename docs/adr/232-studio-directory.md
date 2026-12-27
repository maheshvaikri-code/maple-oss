# 232 • Single-host management of private Studio operators

Opt in with a protected local SQLite directory. Administrative and operator listeners remain bound to loopback. Admin identity is provisioned separately via Phase 13 MFA. Admin credentials never grant database access. The SCIM adapter is local only, restricted to a configured organization and protected by an independent per-launch random bearer. No federation of database owner credentials.

CISO review requires fail-closed checks after authentication and on every managed request. Direct assignment permits one capability ceiling (read, author, reviewer) beneath the existing database role. Team membership grants no implicit access. New SCIM users have no grant. Pin an immutable directory ID in an owner-controlled operator profile. Removing an assignment or suspending invalidates existing sessions. Local machine and service account are trusted. No cross-host enforcement or protection against an operator with direct database or filesystem access is claimed.

Data review requires an atomic history of mutations with opaque identifiers, excluding passwords, bearer credentials, setup secrets and free-form personal fields. Protect the file and backups as personal data. Use only synthetic data during qualification. No existing database migration.
