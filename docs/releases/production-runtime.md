# Production runtime release candidate

Local source candidate on feat/studio-127-150. No package publication, customer activation or cloud changes. [Operator instructions](../production-runtime.md) · [Verification](../qa/production-runtime.md) · [Review](../reviews/production-runtime.md).

Before a site release, verify build provenance, current dependency scans, database backup and isolated recovery, independent identities, model and connector contracts, credential rotation, allowable data classes, monitoring, quotas and stop procedures. Rehearse failure and rollback with the actual topology. Remote qualification and full-rate soak remain scheduled separately. Admit applications individually after their integration tests. Pause new traffic and restore the prior approved capability through the same review process if service objectives regress.
