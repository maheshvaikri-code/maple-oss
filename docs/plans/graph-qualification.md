# Phase 8 · Plan

[Brief](../briefs/graph-qualification.md) · [Decision](../adr/217-graph-qualification.md)

Freeze existing Database, GuardedPlan and loopback contracts. Independently implement the PostgreSQL race in tests/durable/test_guard_processes.py and narrow keyboard coverage in tests/designer/browser.mjs. Review data boundaries separately. Serialize the upgrade rehearsal on a fresh cluster, including old-client reads after rollback. Combine focused tests with the full suite, offline build and isolated installation. Record evidence, review findings and operator stop conditions before local handoff.
