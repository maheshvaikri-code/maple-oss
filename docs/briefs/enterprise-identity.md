# Phase 2 · Enterprise identity and HITL

Provide an opt-in, single-tenant RunServer for confidential OAuth clients. Preserve existing local RunServer and AuthenticationManager contracts. Use synthetic loopback identities and the existing security extra.

1. Authenticate short-lived signed OAuth access tokens bound to the actual mutually authenticated TLS client. Verify issuer, audience, tenant, client, time, key, type and revocation. Fail closed on invalid configuration, ambiguous data and provider failures.
2. Intersect exact token scopes with current host permissions for the authenticated subject, client, method and resource. Deny unknown routes and unauthorized resources. Never derive authority from request attributes.
3. Require independent reviewers for approval decisions and human responses. Reject missing ownership, self-review and spoofed actors. Require an audit acknowledgement before mutation. Recheck after receiving the body.
4. Prove legitimate and denied requests over actual local TLS, including rotation and permission loss. Run regressions and document provisioning, limits and rollback.
