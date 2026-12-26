# Phase 6 delivery

1. Freeze [ADR 215](../adr/215-guardrail-integrations.md), instrument core and durable decisions, test callback failure and revocation.
2. Independently implement Harness replay and fault coverage, Observe decision and cost projection, and Connect and extension enforcement. Each package owns its own tests.
3. Verify linked synthetic traces across separate workers, idempotent projections, cost aggregation and absence of canary values. Check connector dispatch counts and replay determinism. Run independent review, package and full-suite checks.
4. Document the [brief](../briefs/guardrail-integrations.md), operating limits and rollback. Stop new admissions before changing integrations. Preserve protected policies and reconcile open effects. No public release.
