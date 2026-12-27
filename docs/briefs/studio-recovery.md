# Phase 23 • Enterprise availability and recovery

Class L. Operators need evidence that a resident agent pool survives loss of its gateway or PostgreSQL writer without accepting obsolete work.

1. Kill a gateway after execution and before settlement. A separate process must reclaim the work after expiry and reject stale settlement.
2. Demonstrate independent writer failure and combined failure on disposable synchronous PostgreSQL with replay, state parity, old writer shutdown and fencing before promotion. Preserve control history and bound attempts.
3. Isolate fixed arithmetic tasks from credentials and cap their resources. Exercise actual MAPLE agents. No arbitrary code or tenant sandbox claim.
4. Build a reproducible source artifact identified by full revision and independently supplied digest. Verify before execution and reject tampering. Rehearse the same build locally and on Mac plus two Linux workers subject to fresh authorization and capacity.
5. Update the root README for the complete feature and capability surface, document the drill and report evidence, limitations and withdrawal.

No public SDK changes, production failover, new infrastructure, external publication or 24-hour soak. All data synthetic. A missing site window or unavailable host must be recorded as unqualified.
