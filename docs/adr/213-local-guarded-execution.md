# 213 · Local guarded execution
Accepted for local development, 2026-12-25. Extends ADR 212. No distributed authority.

The [brief and acceptance gates](../plans/guardrails-graph-workflows.md) stages 2–4 apply. Freeze these additive Python contracts before parallel development.

* AutonomousConfig.guardrails defaults to None. The host supplies Guardrails from maple.autonomy.guardrails. Its synchronous check(stage, target, value) returns a Decision. Only allow permits execution. Exceptions fail closed. Targets identify the tool, model or agent via trusted names.
* Workflow accepts optional boundary(stage, target, context) returning only None on success. Pass detached WorkflowContext with trailing step_count and workflow_name. Use node names for targets and source:destination for edges. Only sequential node.enter may raise WorkflowPause. Fail closed on exceptions, without automatic retry. Keep decisions outside node journals.
* GraphDefinition(text) in maple.autonomy.graph compiles via compile(handlers, *, boundary=None, ...) to Workflow. Match required stage names against boundary.stages. Bind checkpoints to definition identity. Validate typed inputs, outputs and routes.
* WorkflowGuard in maple.autonomy.guardrails binds policy and local single-use review to run, graph, node, step, retry, revision and state. Reviews are granted by trusted host code out of band. A pause payload alone grants nothing. No raw values in denials. Static distributed compilation rejects guarded workflows.

Host code, handlers and stores are trusted. These boundaries govern engine dispatch only. Denial after an effect cannot roll it back. Never retry an ambiguous payment automatically. No schema migration, external services or new dependencies. Roll back by draining protected runs and reverting admissions.
