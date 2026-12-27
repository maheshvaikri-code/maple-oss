# Phase 14 • Enterprise identity administration

1. Manage organizations, teams, user lifecycle and configurable roles centrally across Studio processes on one trusted host. Durable changes must survive restart. One tenant per directory, one workspace per organization.
2. An independently authenticated directory administrator can inspect and revoke active sessions, suspend users and see security history. Revocation must deny the next protected request, including after reactivation. An administrator cannot use this process for policy approval.
3. Provide a documented SCIM 2.0 Users and Groups provisioning subset for an isolated local client. Keep access assignment independent from provisioning. No partner contact, external deployment, new SDK contract or real credentials.
4. Preserve existing local, OIDC and development modes. Test scope isolation, synchronized changes, stale writes, MFA and authorization, redaction, keyboard and responsive layouts, and real PostgreSQL integration.
