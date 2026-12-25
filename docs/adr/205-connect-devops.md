# 205 · Explicit metadata reads for developer tools

Avoid a generic HTTP proxy. Each reviewed profile fixes an HTTPS origin or requires a trusted operator-configured authority for a self-hosted tool. Pin templates and authentication scheme at construction. Agent input is a single alias mapping to an immutable tuple of path components. Validate components before formatting. Authorize through a new registry for each trust domain and require approval even for public metadata. Validate resource identity when returned and select small typed fields instead of forwarding arbitrary metadata. Treat returned strings as untrusted.

All tests use local fixtures. No new database or host secret store. Operator owns the existing ADR 202 journal and expiry. Keep identifiers and credentials out of tool definitions and errors. Host operators control DNS, TLS trust, account permissions and self-hosted endpoints. Revoke by replacing grants and retiring old registries. Live use requires separate review.
