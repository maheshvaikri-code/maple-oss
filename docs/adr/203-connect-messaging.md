# 203 · Explicit outbound messaging

Only trusted host code constructs a sender. Use the existing Connect gateway, scoped grants, approval and credential hooks. Keep the two fixed provider hosts in a shared HTTPS transport with no proxy, redirect or retry. Use one gateway per tenant and sender identity. The local catalog CLI remains synthetic and cannot send. Pass validated recipient and text only. Return a minimal acceptance receipt. Provider acceptance cannot establish delivery. Treat failure after dispatch as indeterminate. Never automatically resend.

Use synthetic identifiers and ephemeral in-memory HTTP doubles for qualification. No retained dataset or new credentials. The operator owns the existing v1 journal with ADR 202 expiry. Real use would disclose message and recipient to the chosen provider and requires separate authorization, appropriate account settings, consent and retention review. Revoke by withdrawing the registry and credentials.
