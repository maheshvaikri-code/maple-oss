# ADR 230 • Private management surface

A loopback process serves local assets and a same-origin API with a random
per-launch bearer secret. Credentials stay on the host. The process is bound
to one tenant and role. PostgreSQL enforces approval. Dedicated reporting
and workspace connections serve trusted operator aggregates. No browser
database access or role switching. No new package dependencies.

## CISO sign-off
Trust local operators and host configuration. Require exact Host checks,
same-origin writes, authentication, bounded JSON, CSP, no-store, no remote
assets and text-safe rendering. Run each operator in a separate private
profile and process. Never share links or expose this service through a proxy.
Do not permit direct owner publication. No security exceptions.

## Head of Data sign-off
Operator access is limited to one tenant and workspace. Minimize projections
and export only aggregate evidence, never tokens, subjects or workflow payloads.
No browser persistence of credentials or drafts. Existing authority, journal
and review retention apply. Restrict screenshots to synthetic data. No site use.
