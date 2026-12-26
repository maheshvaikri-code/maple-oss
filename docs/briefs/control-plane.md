# Phase 10 • Distributed governance

The enterprise operator needs one policy source for several listeners while
retaining local Phase 9 evidence and human assignment checks.

1. Distribute tenant policy through an existing PostgreSQL writer. Serialize
   competing publications and reject stale versions, foreign tenants and
   unauthorized publication. Revoking a grant must affect other processes
   without restart. Never authorize offline on cached state.
2. Aggregate time-limited decision counts from multiple nodes without copying
   identities or request content to central audit. Demonstrate fail-closed
   admission on missing evidence and authority failure.
3. Simulate proposed access and independent review offline without changing
   live state, calling production providers or recording admissions.
4. Federate explicitly pinned enterprise token issuers under one tenant with
   explicit canonical actor and client bindings. Reject unknown principals,
   wrong certificates, expired and revoked tokens.
5. Test process isolation and the HTTPS listener locally and gate named controls
   in CI. Keep existing defaults. No hosted identity services or deployment.
