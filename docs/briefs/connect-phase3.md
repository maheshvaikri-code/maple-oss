# Phase 3 · developer and DevOps connectors

Class L, enterprise and startup. Let an agent answer narrowly scoped engineering status questions through MAPLE Connect. Assumption for the first developer release is read-only, one useful operation per independent provider. Use the current Connect branch and keep all provider traffic offline during development.
1. Provide 25 distinct working provider profiles as fixed GET lookups including the eight named in the roadmap. Validate request and response contracts with synthetic fixtures.
2. Operator-selected resource aliases only. Enforce per-call approval, tenant-scoped credentials, grant filtering and minimal audit through Gateway and Core. No arbitrary host, path, query, redirects, retries, raw payloads or shell actions from agent inputs.
3. Provide a searchable offline inventory and documented Python API. Package and verify a private wheel with negative and malformed input tests. Preserve messaging and data behavior.
4. No real provider credentials, production calls, cloud provisioning, deployment, repository writes, secret/log retrieval or public release.
