# Phase 14 • Local qualification and rollback

Internal checkout only, runtime ff8307e. The [guide](../studio-directory.md), [verification](../qa/studio-directory.md) and Unreleased changelog cover the new opt-in tools. No SDK version change, PostgreSQL migration, tag, publication or deployment. The [scope review](../reviews/studio-directory-scope.md) governs local acceptance only.

## Before use

Use synthetic aliases and disposable secrets on one trusted POSIX host. Keep each tenant separate. Verify private permissions and terminal, independently enroll the administrator and validate the workspace and PostgreSQL role of each operator. Confirm provisioning alone grants no access. Test revocation before entrusting the lab with a demonstration.

## Rollback

Stop the operator, administrator and provisioning processes. Check for committed policy changes before any retry. Retire credentials and revoke database privileges separately. Keep the directory and history under restricted custody. Before restoring any snapshot reconcile later retirements, suspensions, assignments and revocations against independent records, invalidate prior sessions and test denial. If reconciliation is uncertain, keep services stopped. Use a separate checkout at 632d849 only for independent Phase 13 development. Removing directory enforcement on a running workload could bypass revocations.

## Open gates for wider use

Require purpose and retention approval, tested erasure including backups, independent audit attribution and integrity, current dependency intelligence, provider interoperability, recovery exercises, broader accessibility checks and hosted CI on the release commit. Publication requires separate authorization.
