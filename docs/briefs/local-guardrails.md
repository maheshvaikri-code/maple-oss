# Guardrails and graph workflows · local Phases 2–4

Use the [approved delivery sequence](../plans/guardrails-graph-workflows.md) and [frozen interfaces](../adr/213-local-guarded-execution.md). The local slice extends the private evaluator on the feature branch. Existing users can continue without a boundary.

- Phase 2 requires zero unauthorized dispatch under sync, async, resumed, delegated and previously approved paths. Exercise model, tool and memory gates with scripted responses.
- Phase 3 requires a JSON round trip, typed state, safe edges, bounded cycles, subgraphs and collision-free forks over the existing workflow executor.
- Phase 4 requires synthetic invoice coverage for normal, rejected, manual review, changed approval and recovery paths. A rejected proposal must not be applied. Reuse of stale approval or a child with mismatched inputs blocks acceptance.

The host owns handler registration, actor isolation, policy revisions and reviewer authentication. Keep execution local with synthetic data. No external publication, distributed guard enforcement or production changes.
