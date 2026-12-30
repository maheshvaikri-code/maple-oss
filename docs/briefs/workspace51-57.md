# Workspace operations · Phases 51–57

Start at 24e6deba. Audit existing modules before writing replacements. Put the missing integrations into the private synthetic lab. No real accounts, external deployment, cloud access, publication, live inference, remote hosts or 24-hour soak. Preserve Core contracts, the unpublished SDK 1.0.0, MAPLE colors and the existing approval boundary. New controls and recovery authority are conditional on explicit user decisions.

| Phase | Acceptance |
|---|---|
| 51 | Distinguish a resumable request from failed or uncertain work. Show redacted evidence. Gate closure separately, retain evidence, reject replay and protect unrelated tenants. Never resolve external effects by guessing. |
| 52 | Dispatch handbook work by intent with deterministic fallbacks, no arbitrary tools, and observable routing decisions. |
| 53 | Make saved context useful across gateways and restarts. Scope recall to the current tenant and thread and support a fresh lookup. |
| 54 | Compare matched handbook answers and model rewrites on a versioned synthetic set. Separate evidence checks from answer quality and unknown usage from zero. |
| 55 | Inspect the actual execution graph and its stage results. Keep production editing and deployment disabled. Reuse existing Designer for authoring. |
| 56 | Make the local worker lab scalable and reproducible with bounded replicas, startup checks, shutdown and rollback. Verify provider-neutral installation boundaries. |
| 57 | Run a repeatable matched comparison of one versus multiple workers per stage. Check saved outcomes, replay and tenant isolation. Record percentiles, failures and scope without extrapolating to competitors. |

## Accepted scope amendment

The [approved plan](../plans/workspace51-57.md#approved-boundary) supersedes the initial gateway requirement above. The user limited Phases 52–55 to local tools and reports. Phase 53 therefore verifies tenant and thread scoped recall across independent local CLI processes and restarts only. It does not change gateway recall. Phase 51 permits separately authenticated, audited closure only for disposable synthetic lab requests, with no model retry.
