# Phase 7 · Local enterprise capacity candidate

See [scope sign-off](../reviews/capacity-scope.md) and [qualification](../qa/capacity.md). Runtime and tests at d9989a6. No version allocated, tag, external publication, merge or deployment.

- Existing defaults remain in place. The two approved optional arguments, session behavior, admission responses, queue ordering and recovery procedure are in [capacity guidance](../capacity.md) and the Unreleased changelog.
- Verify production sizing separately. Sum per-pool database limits, budget for unpooled operations, test slow heartbeats and measure representative tenant workloads. Per-process ceilings cannot enforce a global concurrent budget.
- Before external release, qualify the exact release commit with hosted CI, current dependency advisories and package installation. Review the existing local XML parser finding and choose a fresh version. Obtain approval for publication. The production-like multi-host run and deferred 24-hour soak remain separate.
- Drain, reconcile effects, and restart without connection reuse to roll back session changes. Restore the preceding qualified build for queue behavior. Keep equivalent tenant enforcement when changing configuration. No migration required.
