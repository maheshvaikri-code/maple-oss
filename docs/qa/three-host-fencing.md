# Three-host fencing review · H4

**Promotion blocked.** A separate replication rehearsal may measure replay
while aroora remains the sole lab writer and the KVM stays in recovery.
The reviewed plans supply neither independent fence evidence nor a promotion
decision. This is a document review. No hosts, controls or replication
results were observed by the reviewer.

## Rehearsal boundary

- Confirm the worker exercise has ended, including KVM children and tunnels.
  Use a fresh exercise ID, private synthetic cluster and no workers. Enforce
  [site admission and stop conditions](../plans/pool-site.md) and the
  [December limits](../plans/three-host-pools.md) including shutdown time.
  Defer if monitoring, isolation, evidence retention or cleanup cannot fit.
- Apply [ADR 183](../adr/183-three-host-pools.md) with verified TLS hostnames,
  separate restricted replication credentials and a negative login check.
  Trust the Mac for transport and independent receipts. A tunnel failure
  cannot establish that aroora lost write access.
- Record synchronous settings and peer state, freeze all writers, and capture
  the final primary flush position. Compare replay only on the verified
  cluster and timeline. Record recovery mode, replay position, queued receipt
  and any [readiness blockers](../durable-readiness.md) on the Mac. Leave
  `writer_fenced` false. Never trigger promotion or resume dispatch here.
- Save redacted evidence outside temporary storage before scope expiry.
  On uncertainty, keep dispatch closed and escalate immediately. A tmpfs
  teardown can lose both histories. If preservation is required and cannot
  be guaranteed, defer. Record missing evidence as unresolved.

## Evidence required for a future handoff

1. Obtain fresh, incident-specific proof of admission freeze, drained writers,
   disabled restarts and reconnects, final flush, synchronous durability,
   candidate identity and timeline ancestry. Check unpaused replay through
   both the final flush and received WAL.
2. An independent verifier must positively confirm through infrastructure
   controls that the old lab writer cannot run or write its storage even
   after restart. Record the exact target, action, UTC time, verifier and
   readback. A stopped scope, timeout or empty worker registry is insufficient.
   Abort if fencing would touch unrelated workloads. Keep aroora powered on.
3. Compare every workspace's independent receipt ledger in both directions.
   Resolve leases, uncertain work and reconciliation holds. Review full
   results, effects and other cluster or coordination state. Refresh evidence
   after any change. Even a clear report requires a separate explicit incident
   lead decision before promotion.
4. Before reopening dispatch, verify a new timeline, one writable authority,
   continued fencing, grants, retired-login refusal and audit continuity.
   Reconcile original receipts and verify one run and task on key replay
   during controlled recovery. Keep the former timeline offline.
