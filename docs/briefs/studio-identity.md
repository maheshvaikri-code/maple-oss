# Phase 13 • Studio identity

1. Preserve the default private key lab. Provide selectable local username/password with mandatory authenticator code, or enterprise single sign-on via OIDC with mandatory issuer MFA. No key fallback in either mode.
2. Bind one configured identity to the exact tenant, workspace, operator login and role. Enforce author/reviewer privileges on server and keep PostgreSQL approval checks authoritative.
3. Bound guessing, prevent replay, expire idle and absolute sessions, revoke on logout and reauthentication, and clear private UI after expiry.
4. Verify with synthetic local identities, browser interaction, real PostgreSQL and signed OIDC responses. Keep production and external providers offline. No new public SDK, persistent account service or release.
