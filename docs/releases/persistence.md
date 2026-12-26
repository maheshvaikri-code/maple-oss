# Phase 5 · Local persistence candidate

The [project reviewer](../reviews/persistence-scope.md) approved local entry at 6a44052. [Verification](../qa/persistence.md) covers the implementation, upgrade, rollback and installed applications. No release version, tag, push or deployment.

Before adoption, read the [upgrade guide](../persistence.md). StateStore now takes ownership of a dedicated SQLite file and upgrades it to format 2. Positive conditional sets require a live matching key. Quiesce old writers and invalidate prior tokens. Reserve storage for the migration and back up consistent state. PostgreSQL requires the schema owner for installation. Preserve all revision inputs.

Before external release, run the exact revision through hosted CI and fresh advisory checks. Review the existing tools XML finding, compatibility and versioning. Verify realistic data copies, storage capacity, service permissions and restoration before production changes. Obtain approval for publication and deployment separately. For rollback, stop writes, preserve evidence and reconcile outstanding work against the prior qualified backup. Do not let older StateStore writers bypass the clock.
