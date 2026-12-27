# Phase 24 • Enterprise multi-site resilience

Class L. Recover the synthetic resident pool on a separate gateway and database while preventing stale work and unsafe promotion.

1. Automate a single-use handoff through preflight, verified fencing, operator authorization, promotion, independent readback and restricted reopening. Block stale, inconsistent or replayed evidence. Failure must not imply permission to repeat an uncertain promotion.
2. Compare synchronous standby identity, replay and complete pool state against a frozen source. Verify a new writable timeline and preserved pool state after promotion.
3. Exercise independent primary and recovery gateway processes, a transferred outstanding answer, retry bounds, credential generation and stale denial. Demonstrate a second handoff to a rebuilt standby in local qualification if feasible.
4. Run disposable local PostgreSQL and scoped physical Linux labs subject to fresh approval, site gates and VM availability. Record precise limits and do not extrapolate geographic or production availability.
5. Update README, diagrams, runbook, rollback and evidence. No public SDK, dependency, production, merge, publication, live customer data or 24-hour soak.
