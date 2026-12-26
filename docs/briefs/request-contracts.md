# Phase 3 · Request validation and API contracts

Starting at 6281d75, consolidate the HTTP JSON checks for RunServer, EnterpriseRunServer, Graph Designer and the two Python MAPLE Web gateways. Keep the existing wire responses, size limits, authorization and operations boundaries. Preserve valid clients and the custom gateway dispatch contract.

1. Reject ambiguous request headers, unsupported body encodings, malformed UTF-8, duplicate keys at any level, nonfinite numbers including overflow, invalid Unicode, excessive nesting, truncated bodies and non-object roots before dispatch. Bound reads using the host limit.
2. Enterprise POST routes require a known top-level field set. Keep existing business validators, opaque user data, approved operations and host-owned access checks. Existing local extension fields remain compatible.
3. Exercise the same negative corpus on real loopback connections. Assert client errors without private input echoes, state mutation or successful enterprise admission. Verify valid operations, exact byte limits and existing clients.
4. Add required CI evidence, reference material, operator guidance, regression results and independent review. No new dependencies, public endpoints or remote activity.
