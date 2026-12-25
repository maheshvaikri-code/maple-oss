# 206 · Data plane metadata only

Reuse ADR 205 for bounded HTTPS reads. Prefer direct first-party resource endpoints to a generic request proxy. Separate host-managed SQL connections from the HTTPS transport. Use only fixed parameterized catalog queries. S3 uses a single operator-authorized HEAD request pinned to a virtual-hosted object and never downloads a body. No automatically obtained credentials, cloud SDK calls or deployments.

The existing Connect gateway keeps tenant and actor grants, dedicated per-call review, credential resolution and metadata-only audit. No new persistent data. Synthetic snapshots, test schemas and local credentials are operator-owned under ADR 202 expiry. Host code, DNS, TLS trust, read-only accounts and driver behavior are trusted. Operators control connector configuration and timeout settings. Never attach a production account during qualification. Roll back by withdrawing the registries and uninstalling the isolated preview.
