# Studio projects review

The [brief](../briefs/studio-projects.md) covers local management. Independent reviewers inspected the code and tests from baseline 88a37421. No dependencies changed.

- G4 initially found partial persisted grants after a late binding conflict. The launcher now validates the whole batch on a copy. The regression compares the catalog bytes and reviewer view. The draft confirmation and macOS temporary socket path were corrected. Code review cleared the findings.
- G5 security initially blocked the real listener because default reviewer access was irrevocable and some database transactions could write. Persistent projects now deny by default, allow explicit revocation and reset grants on newly bound environments. Business reads have both route and transaction restrictions. The security reviewer cleared the veto for local read-only bindings. Endpoint fingerprints assume a stable socket path and database name. The operator must protect those endpoints.
- Independent QA confirmed role and environment isolation and input limits. A concurrent run hit the macOS shared-memory allocation limit. Each disposable environment now uses one PostgreSQL instance with an owner-only Time Travel database. The final browser run exercised three environments. The host can still run out of resources. A failed launch does not authorize another scope.

See [results](../qa/studio-projects.md). This review covers neither network exposure nor production writes.
