# Phase 40 · Persistent retrieval lifecycle

Operators need a bounded local corpus whose read permissions and deletion decisions survive restart. Use synthetic data only, no external services, credentials, deployment or public API changes.

1. Persist identical identifiers independently in distinct tenant and workspace scopes. Admit only a current authorized reader before ranking. Validate with negative controls.
2. Change access through versioned replacement. At expiry or deletion remove live content, deny stale writes and prevent time regression after reopening. Verify conflicts, concurrency, storage errors and malformed inputs.
3. Detect corrupted records, reject mismatched recovery checkpoints and rehearse restoring a current snapshot on a fresh file. Require an independent trusted pin for recovery.
4. Exercise the lifecycle offline and emit only aggregate results. Preserve existing retrieval behavior and default APIs.
