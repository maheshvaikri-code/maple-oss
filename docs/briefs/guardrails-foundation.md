# Runtime guardrail foundation · local Phase 1

Class L · enterprise and startup profiles. Parent plan [Guardrails and Graph Workflows](../plans/guardrails-graph-workflows.md). Initial scope is a private executable policy contract. Preserve existing agent, tool and Workflow APIs. No authorization to publish this work.

1. A host binds a versioned policy to a tenant, named execution stage and optional exact target. A deterministic condition can match a proposed state value. Invalid configuration is rejected before use.
2. A decision names the applied revision and reason code without exposing state. All applicable restrictions apply. Denial dominates approval, and only an explicit allow permits dispatch. A missing required fact, stale revision, unavailable stage or expired evaluation budget cannot authorize an action.
3. A policy definition can round-trip through strict JSON without importing code. Reject unsupported versions, unbounded input, duplicate names, invalid operators or unknown fields.
4. Preserve the baseline of existing agent, tool and workflow guardrails. Run focused negative tests and document the limitations before runtime integration.

No live effects, external service, model judgment, public API, persistence, approval consumption, graph engine rewrite or automatic runtime enforcement in this first slice.
