# Phase 41 · Workflow migration and SDK parity

Operators need to know which portable workflows can move between Core and MAPLE Web without silently losing routing. Use the existing enterprise v1 topology input. No new SDK exports, external adapter dependencies, partner access or expanded execution authority.

1. Convert bounded stateless chains and explicit single-wave fork/join groups to deterministic Core v1 and Web Network v1 data. Never run imported data. Reject ambiguous inputs and unsupported semantics without echoing them.
2. Run a fixed synthetic comparison corpus in the real Core and Web SDK runtimes. Check dependency barriers, step membership, completion, terminal identity and refusal on drift. Cover shuffled declarations, limits, repeated groups and negative controls.
3. Document the input, outputs, failure behavior, migration boundaries and reproducible local and hosted checks. Keep all existing APIs and the original linear checker unchanged.
