# Phase 11 • Enterprise governance operations

1. Give trusted administrators a local console for policy drafting, comparison,
   independent approval and rejection. Persist proposals across restarts,
   refuse replay and stale publication. Enforce distinct database principals.
2. Manage access through canonical identity grant onboarding, changes,
   offboarding and expiry. Revocation must reach running nodes. Issuer accounts
   and key custody stay with the identity provider.
3. Show redacted decision aggregates, version, expired grants and automatic
   drift checks against an independently retained tenant policy baseline.
4. Rehearse writer loss and recovery with disposable local PostgreSQL,
   verifying policy and decision continuity and refusing stale access.
5. Measure bounded multi-host synthetic governance requests with separate
   timings and correctness checks. No production deployment or long soak.
