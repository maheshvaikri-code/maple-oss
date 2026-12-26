# Phase 5 · Persistence integrity

Base 6cac064. Use disposable local stores and keep production offline. No new dependency, network contract or destructive migration.

1. SQLite StateStore must serialize compare-and-set and delete across instances. Persist increasing versions through reopen and delete/recreate. Preserve old rows, reject stale versions and roll back counters and data together on write failure.
2. Validate SQLite bootstrap for StateStore, Designer, Observe, quota, Connect events and controls, communication resume and distributed monitoring. Reject incompatible, partial or future schemas before mutation. Preserve compatible data across reopens. Inventory other persistence paths and limits.
3. Record ordered durable PostgreSQL installation evidence in the existing owner transaction. Refuse drift and unknown revisions. Verify repeat install, injected failure, prior client compatibility and grant preservation. Preserve exact login refusal checks during credential rotation even if driver cleanup masks the original error.
4. Document safe upgrades, recovery, uncertainty and rollback. Verify with independent reviewers, local regression and real disposable databases. No release or production operations.
