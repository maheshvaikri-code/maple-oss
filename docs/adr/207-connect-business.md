# 207 · Business metadata reads

Reuse the Phase 3 bounded HTTPS profile and Phase 4 operator model. A generic URL proxy permits excessive scope. Vendor SDKs could automate credentials but would introduce dependency and deployment costs. Fixed GET routes can share existing alias validation, approval and error handling while keeping each projection independent.

Operator configuration → one scoped Gateway → grant and approval → alias mapping → one GET → resource identity and scalar validation → caller. Denial or invalid input stops before dispatch. Provider errors fail the individual call. ADR 202 audit and local expiry apply. No new persistent data. Trust the host for DNS, TLS, token scope, logs and access decisions. Process responses in memory only. Use synthetic records only. Keep names, notes, balances, payment instruments and customer identifiers out of results. Reassess before any live use or expansion to writes.

Limit each operation to 256 aliases, each response to 1 MiB and transport timeout to 10 seconds per socket operation. No automatic retry. Roll back by withdrawing the configured operation and retiring the isolated install.

## Threat model and data inventory

The host is the policy boundary. An agent may attempt to choose an arbitrary resource, add a URL or request another tenant’s operation. Exact string arguments, immutable alias snapshots, non-overridable fixed hosts and actor-scoped grants constrain these requests. A malicious service could reflect a customer record, send duplicate keys or return a different entity. Reject malformed bodies, require a matching resource identifier and expose only selected typed fields. A matching resource identifier alone cannot establish account identity. Isolate gateways and credentials by account. Reject aliases in the approval callback before resolving any token.

| Data | Owner and purpose | Lifetime and boundary |
|---|---|---|
| Fictional provider fixtures and templates | Maintainers, repeatable contract tests | Source-controlled synthetic data only |
| Tenant, actor and service grants | Trusted local operator, access decisions | In memory for one gateway |
| Aliases and target tuples | Operator, resource selection | In memory for one configured operation |
| Synthetic header values and raw replies | Operator, local transport qualification | Process memory only during calls |
| Selected metadata | Calling host, status checks | Returned to caller, no new storage |
| Opaque principal IDs, operation, request ID, outcome and time | Operator, troubleshooting | ADR 202 private workspace until trial end or 24 hours, whichever comes first |

No provider account, personal data, customer export or payment processing in this qualification. No additional data processor or persistent store. Reopen for privacy, residency and provider agreement assessment before live use. No exception requested. Review by 2027-01-25 or before live use.
