# Phase 8 · Local recovery qualification

See the [scope decision](../reviews/assurance-scope.md), [verification](../qa/assurance.md) and [operating procedure](../recovery-assurance.md). Drills, tests and workflow are unchanged since 9cf790c. This is a local engineering decision. No release version, tag, push, publication or deployment.

- The recovery suite and negative checks are wired into durable CI. The [operator guide](../recovery-assurance.md) explains the prior Git object, PostgreSQL requirements, retained files, timing windows, service boundaries and response to failure.
- Before a release, run hosted CI on the exact release revision, check current advisories and review tooling scanner findings. Require a clean versioned build and a separate publication decision.
- Before production readiness claims, set site-specific recovery objectives and test independent writer exclusion, multi-host network partitions, real backup retention, off-site restoration, peak workloads and the deferred long soak. Lab promotion authority never applies to production.
- Stop on a missing receipt, effect discrepancy, lost fence, missing authorization, incompatible revision or incomplete probe. Preserve evidence, isolate writers and reconcile before resuming. Restore the previous compatible worker revision with overlap only on a verified authority. No application schema rollback is introduced by the tooling.
