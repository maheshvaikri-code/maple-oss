# Phase 19 • Local qualification boundaries

Checkout-only preview on feat/studio-distributed-operations. Version stays Unreleased. No public API version, registry package, tag, hosted CI, merge or deployment. [Operator steps](../studio-distributed.md) and [test evidence](../qa/studio-distributed.md) accompany this branch.

## Admission

Keep data synthetic. Verify reporting-only logins, dedicated local accounts and storage, channel pinning, receiver certificate, receiver-side idempotency, stable time, retention and independent witness custody. Confirm that every Studio operator is authorized for the roster. Review notification IDs and recent outages before authorizing any resends. A full outbox can outrun the poller. Alert on process exit and stale samples separately.

## Withdrawal

Stop new collection. Close pipes and stop dispatch before retiring operator processes. Account for claimed and quarantined notifications with the receiver. Preserve evidence including the journal, queue, snapshots, witnesses and receiver receipts under separate custody. Remove the background and delivery flags and resume the earlier managed Studio configuration from 0e81e54 in a separate checkout. Check current workspace, source age and pending pauses. Do not point a fresh queue at historical notifications without reconciliation. The Phase 18 journal schema remains unchanged. No PostgreSQL migrations or application grants need reversal.

## Open qualification

The [site exercise](../qa/studio-distributed-site.md) used transient synthetic clients and offline replay. It did not install collectors on the remote hosts, qualify multi-writer failover, test remote storage recovery or deliver to a production partner. Human accessibility testing, real service integration, release approval and the deferred full-rate soak remain separate.

## Local decision

[Scope review](../reviews/studio-distributed-scope.md) approved entry for private synthetic checkout use only. Accepted the [final regression](../qa/studio-distributed.md) at c7fb33f with the stated capability exclusions. No registry, external release or production approval.
