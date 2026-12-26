# Enterprise governance • Phase 9

Operators need consistent, reviewable admission decisions for an enterprise
listener. The owner approved an opt-in maple.security.governance module.
Preserve existing policy and server signatures and defaults.

1. Enforce tenant, role, purpose, classification clearance, exact route, client,
   subject, scope and expiry together. Recheck before dispatch and preserve
   independent human review. Support monotonic live policy replacement.
2. Persist tenant-bound pseudonymous evidence locally with bounded retention,
   capacity and fail-closed admission on write failure. Never persist raw
   identities, paths, tokens, bodies or callback errors in evidence.
3. Demonstrate isolation and human approval on the real loopback listener.
4. Aggregate retained decisions without tags. Require named passing control
   tests in runtime quality CI and document operations and residual risks.

Synthetic local qualification only. No production policy changes, distributed
policy propagation, legal certification, or change to the underlying workflows.
