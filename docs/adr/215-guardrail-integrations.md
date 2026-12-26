# 215 · Guardrail integrations

Accepted for private development. Keep authorization in the Phase 1–5 evaluator and authority. Observations describe policy evaluations, never proof of dispatch. No database or wire changes. Operator access to source checkpoints and ledger retention remains host controlled.

Frozen contracts for parallel implementation

* Guardrails(..., observe=None) and GuardedPlan.step(..., observe=None) accept a trusted synchronous callable(stage, effect, reason). Emit only fixed stage names and evaluation codes. No unbound allows. Ignore callback returns and isolate exceptions. Recheck authority after callback before granting. Host supplies a separate sink per tenant, run and producer.
* maple.observe.guardrails.GuardTrace(ledger, *, producer, trace_id, agent) implements the callable using existing Event and Ledger. Add .durable(status) for idempotent transition projection, .model(...) for priced model usage, .summary() for decisions and costs across producers on this trace. No source IDs in telemetry. Host supplies opaque correlation identifiers and stable IDs for usage. Reject malformed metadata.
* maple.harness.guardrails.simulate(graph, policy, inputs, outputs, *, fault=None, approve=False, observe=None) runs a real GraphDefinition in memory using synthetic JSON outputs by node name only. Deterministic report includes status, covered and missing edges, blocked attempts and approval handling. Only declared synthetic faults. Bound work and hide rejected data. No live handlers. Report attempted and traversed edges separately.
* Gateway(..., guardrails=None) opts into tool.before and tool.after, enforces tenant binding, rechecks before execution after approval/credential resolution and preserves original grants and audit. maple.connect.guardrails provides a guarded host extension adapter and graph node adapter for Gateway calls. No arbitrary imports or downloads. Guard denial and review block unapproved effects. Hosts declare effects explicitly on distributed plans.

Trusted host owns the ledger, opaque IDs, registry and callbacks. Protect the ledger as operational metadata. Safety takes precedence over observer availability. Revocation, outage, mismatched tenant and invalid decisions fail closed. Test all paths with synthetic fixtures and isolated local infrastructure.
