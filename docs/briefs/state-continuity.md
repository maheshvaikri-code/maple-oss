# Phase 6 · State continuity

Class L. The product owner requested scoping and starting the remaining
enterprise work. A replacement agent needs its authorized context, outstanding
requests and current assignments after client or worker loss. A delayed
old worker must not resume ownership. The following is a development
increment using synthetic data on one machine.

- SC1. An authorized second login can restore persisted conversation turns
  and shared memory. A stale edit or conflicting retry cannot overwrite them.
- SC2. A sender can disconnect after submission. The permitted recipient
  finds the request without a notification, replies after restart and the
  sender recovers the same result. Duplicate requests, changed retries and
  wrong actors are covered by live tests.
- SC3. After a committed grant loss a preauthorized successor can recover
  a checkpoint without the previous client. Prevent recovery while the owner
  remains authorized. Record actor, previous version and resulting owner.
- SC4. Demonstrate the combined flow across independent process lifetimes.
  Deny cross-workspace access and verify the installed kit.

Keep Agent.send, Agent.request, MAPLE mailbox and both independent apps
unchanged. No new service, external deployment, paid provider, destructive
migration or full-rate soak. No automatic retry of external side effects.
