# Phase 15 • Studio identity hardening

1. Multiple trusted Studio processes can share directory state through PostgreSQL. Stale edits conflict, committed revocation denies the next request, outages fail closed.
2. Give operators a retention and recovery process for synthetic identities. Test logical erasure of retired names and expired sessions, reject rollback of untrusted backups and invalidate restored access.
3. Attribute administrative changes to named profiles. Authenticate audit history and detect modifications including truncation against a separately retained checkpoint.
4. Exercise managed OIDC and provide SCIM clients with discovery of the supported subset. Keep provisioning independent from grants.
5. In shared mode require a distinct authenticated administrator to approve access grants and role changes. Support rejection and expiry, deny replay and stale approvals.

Local synthetic work only. No site trial, real data, hosted services, SDK change, migration of existing directories or production assurance.
