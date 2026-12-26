# ADR 229 • Govern the existing writer

Use a dedicated tenant database and distinct restricted author and reviewer
logins. The database owner provisions and retains break-glass access. Prefer
a terminal console over an additional network service. Use the Phase 10
publication and acknowledgement order. Retain a trusted expected snapshot
away from the database. Review the full diff before applying any change.
This internal tooling introduces no supported package API.

## CISO design sign-off
Trust the PostgreSQL owner, protected socket or verified TLS, operator identity
provisioning and independent baseline custody. Never accept actor names as
proof of identity. Pin the reviewed proposal, bind publication to the base
version and reject self-review. Constrain remote clients to opaque synthetic
messages over pinned SSH with no database credentials or exposed ports.
Recovery authority applies only to disposable local resources. No exceptions.

## Head of Data design sign-off
Security operations owns policy drafts, login attribution and issuer-neutral
grant records. Limit proposal retention, restrict comparisons to operators,
omit principal and route details from dashboard output, and apply backup
expiry separately. Local qualification uses synthetic identifiers. Reviewed
2026-12-26. No production assurance or regulatory certification.
