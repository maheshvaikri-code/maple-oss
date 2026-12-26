# Phase 8 · Guarded workflow qualification

Operators need evidence that adding guarded plans preserves legacy work, prevents duplicate dispatch during contention and can be rolled back safely. Scope is synthetic local qualification of the [roadmap](../plans/guardrails-graph-workflows.md), through Designer.

1. Exercise an upgrade from the branch base, repeat installation and run a previous client against the upgraded schema. Preserve pending legacy work and guarded history. Test via the operator rehearsal.
2. Race independent worker processes on one approved guarded effect. Assert one dispatch, one completion and a durable outcome. Run with the existing PostgreSQL failure tests.
3. Exercise keyboard-only editing, validation, comparison and audit at narrow width in the browser suite. Verify the installed wheel separately.
4. Run the legacy suite with local PostgreSQL and NATS. Record package, security, compliance and independent review results with limitations.

No live actions, remote hosts, public release, destructive downgrade, full-day soak or regulatory certification.
