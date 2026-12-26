# Phase 9 local engineering handoff

[Scope decision](../reviews/governance-scope.md) · [Verification](../qa/governance.md) · [Operator guide](../governance.md)

The opt-in API and CI checks are unchanged since d86ef3e. This feature is
recorded under Unreleased. No package version change, push, tag or deployment.
Existing EnterpriseRunServer users retain the configured policy.

Before publication, verify current dependency advisories, hosted CI and a clean
versioned build on the intended release revision. Obtain publication approval.
Before enabling real tenants, validate the host's policy distribution, key
custody, journal continuity at restart, storage capacity and retention schedules.
Apply the [privacy review](../qa/governance-privacy.md) and rehearse recovery.

On inconsistent policy versions or lost evidence, stop managed admission,
protect the journal and reconcile against the trusted host configuration.
Restore the previous validated rules under a higher version. An application
rollback requires a reviewed equivalent access policy before resuming service.
No existing application database migration is required.
