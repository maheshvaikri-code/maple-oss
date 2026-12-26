# Phase 6 · Local runtime resilience candidate

Review the [scope decision](../reviews/resilience-scope.md) and [qualification record](../qa/resilience.md) together. The last implementation commit is f2e511d. Subsequent evidence and checklist commits do not change executable files. No release version was allocated. No tag, remote push, merge, publication or deployment occurred.

- Local verification covers the Core suite, a disposable PostgreSQL instance and NATS, browser checks, package scans and independent review. The [operator guide](../resilience.md) and Unreleased changelog explain compatibility and recovery.
- Before rollout, validate descriptor limits, downstream deadlines, health probe behavior under saturation, timer cancellation and reconciliation of uncertain writes. Include the deferred long soak in production qualification.
- Before publication, obtain release approval, choose a fresh version after compatibility review, run hosted CI on the exact release commit, refresh dependency advisories and review the existing tools XML finding. Rebuild and verify install from the approved artifact.
- Roll back by draining writers, reconciling outstanding effects and restoring the last qualified compatible build with upstream limits. No schema change in this phase.
