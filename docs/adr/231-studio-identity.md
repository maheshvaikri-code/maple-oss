# 231 • Authenticate one Studio operator per process

Keep the Phase 12 loopback trust boundary. Select exactly one login method at launch. Use restricted per-operator files for local enrollment and external identity pins. Do not trust role claims or browser-provided identity context. A shared directory and mutable user administration would require a separate custody and lifecycle model.

CISO design review requires password hashing, mandatory MFA, exact OIDC issuer and principal pins, PKCE and per-tab correlation, no redirect following at token exchange, restricted login attempts and revocable opaque sessions. Fail closed on configuration or dependency errors. Continue to use separate operator logins for approval.

Data review limits identity inputs to the selected operator. No credentials in URLs, logs, analytics or persistent browser storage. The callback carries a transient authorization code and state, immediately removed. A tab-scoped random binding survives the round trip only. Keep enrollment records out of the checkout. Stop the process for immediate offboarding and rotate secrets independently. No release or site authorization.
