# Harness delivery

G2 · [Brief](../briefs/harness.md) · [Decision](../adr/173-maple-harness.md)

1. Build the SDK, isolated crash drill and receipt reader independently.
2. Wire the CLI and offline scenarios. Keep optional dependencies lazy.
3. Reconcile, test through a clean wheel, run live drills and the full
   suite, request independent code, QA and security reviews.
4. Package locally. Retain the release-only full-rate soak decision.

Only the top-level CLI dispatch touches an existing runtime module. No
generated graph or graphify executable was available. Direct inspection
identified Tool, EvalCase, DurableClient and DurableWorker as reuse points.
Rollback by reverting the additive namespace and dispatch commits together.
