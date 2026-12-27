# Phase 17 local qualification

This is a checkout-only change on `feat/studio-operations` through b5fb548, tracked under Unreleased. Existing SDK and package versions stay unchanged. See the [operator guide](../studio-operations.md), [verification record](../qa/studio-operations.md) and [scope decision](../reviews/studio-operations-scope.md).

## Preflight

Keep all records synthetic. Confirm loopback-only service, operator privileges, the tenant-wide policy reporting audience and exact workspace ownership of a private existing ledger. Use the five-profile lab for demonstrations. Check timestamps and source coverage before responding to an incident. Allow for the memory cost of a complete window scan in each Studio process.

## Withdrawal

Capture approved redacted evidence before stopping Studio. In-memory incident state is lost at shutdown. To disconnect Observe, restart without both Observe options. To withdraw the feature, stop the operator instances, return to a clean checkout of aa8416c, omit both new arguments and restart with the prior profiles. Verify sign-in, workspace and policy reads. Keep the ledger, directory and database contents intact. No schema migration or grant reversal is required.

## Limits

[One monitored client](../qa/studio-operations-site.md) and a local outage exercise cover synthetic reporting failures. They confer no production failover, on-call delivery, workload repair or real-data approval. Aroora, a sustained 24-hour test, human accessibility qualification and production retention decisions remain outside this run. No hosted CI, push, merge, registry build, tag or deployment was requested for this phase. Any public release needs separate approval and exact-release verification.

## Local decision

[Scope entry approved](../reviews/studio-operations-scope.md) for private synthetic use. Local checkout qualification accepted with the documented capability exclusions and site limits. The final tested code was b5fb548. Changes through 9a47e06 after that point cover documentation and evidence only. Registry and deployment steps remain closed.
