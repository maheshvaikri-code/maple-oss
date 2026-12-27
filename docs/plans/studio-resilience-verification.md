# Phase 16 • Verification matrix

Use a fresh private PostgreSQL 17 data directory for each destructive scenario. The drill owns both nodes and accepts no site configuration. It must leave unrelated services alone.

| Scenario | Evidence required |
| --- | --- |
| Existing deployments | Phase 14 and 15 tests remain green. File, shared image and relational storage are explicit alternatives. |
| Native identity | A real assignment requires approval, one concurrent edit wins, revocation denies stale sessions. Provisioning cannot grant access. |
| Scale | Native relations exceed 16 MiB. Indexed session checks, changes and the 200-event view still operate. Report fixture method separately from throughput. |
| Custody | Independently enrolled MFA profiles can request and decide. Revocation, changed credentials, emergency expiry and forbidden emergency operations fail closed. |
| Evidence | Private create-only export, independent witness, old key denied after rotation, altered content rejected, retained evidence verified offline. |
| Failover | A matching synchronous standby receives a committed revocation and a durable workflow receipt. Compare replay, identity and receipt evidence before promotion. Verify writer exclusion and timeline ancestry. Show replay refusal. |
| Recovery | Compare independent evidence before restoring service. Revoke outstanding grants, administrator bindings, sessions and approvals. Prove retired records stay absent and old credentials fail. |
| User journey | Exercise the actual Studio browser and managed authentication. Verify responsive layout and keyboard workflow using the existing browser matrix. |
| Wider use | Keep physical host qualification, provider acceptance, retention approvals and deployment evidence distinct from loopback results. |

Abort if a fixture endpoint is not private, data differs, the source fence is uncertain, or the controller has already attempted promotion. Never retry an ambiguous promotion.
