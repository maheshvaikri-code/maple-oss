# 205 · Explicit metadata reads for developer tools

Avoid a generic HTTP proxy. Each reviewed profile fixes an HTTPS origin or requires a trusted operator-configured authority for a self-hosted tool. Pin templates and authentication scheme at construction. Agent input is a single alias mapping to an immutable tuple of path components. Validate components before formatting. Authorize through a new registry for each trust domain and require approval even for public metadata. Validate resource identity when returned and select small typed fields instead of forwarding arbitrary metadata. Treat returned strings as untrusted.

All tests use local fixtures. No new database or host secret store. Operator owns the existing ADR 202 journal and expiry. Keep identifiers and credentials out of tool definitions and errors. Host operators control DNS, TLS trust, account permissions and self-hosted endpoints. Revoke by replacing grants and retiring old registries. Live use requires separate review.

## Alternatives and limits

An alias avoids putting infrastructure coordinates into agent tool definitions. Direct resource arguments would require each model to understand provider-specific path semantics and could let it enumerate resources outside its assignment. A dynamic URL field would also let the caller route a host credential to an unrelated server. The operation therefore snapshots the mapping at registration. To narrow or revoke a grant, withdraw the existing registry and issue a replacement.

The operator maps one authenticated identity to each tenant and provider. Use separate installations for different resource policies. Public package endpoints operate without a credential. All profiles require a fresh decision. An approval is for one invocation. Validation or network failure produces no result. Endpoint responses are treated as untrusted input and must match the profile. Do not automatically act on a status field or infer deployment readiness from one response.

The private test harness uses synthetic JSON and in-memory HTTP requests only. No live TLS, organizational trust, provider scopes, quota, service availability or API version certification follows from passing these tests. Release review must revisit host trust, credential scope, rate limits and data classification before production use.
