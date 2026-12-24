# Three-host MAPLE pool trial

The [December 24 results](../qa/three-host-pools.md) cover the separately authorized lab window.

**Original offline preparation instructions.** Keep aroora off and the busy production KVM
untouched. No login, transfer, installation, VM provisioning, application
changes or remote checks are part of this plan's preparation. No 24-hour
soak. The [previous pair](../qa/two-host.md) used one database and
short-lived workers. Its results cannot qualify this candidate.

## Proposed roles for a separately authorized window

| Host | Normal operation | Handoff exercise |
| --- | --- | --- |
| Mac | Independent observer and synthetic submitter. Retain pins, expected grants, original receipts and timings outside both databases. | Freeze submissions and compare independent records before allowing dispatch. Record shared power or network dependencies with aroora. |
| aroora (local Linux) | Initial disposable PostgreSQL primary. Run an isolated MAPLE pool in the worker exercise only. | Flush the final writes and remain fenced after cutover. |
| Cloud Linux KVM | In separate windows, run either a single-slot MAPLE pool against aroora or a disposable physical standby. | Only the standby job may run. After verified fencing and separate promotion approval it can become the lab writer. Run the recovery pool on the Mac in a separate process under the runner identity. |

Use one private lab database authority at a time. Keep all production
services, ports, accounts, databases and workloads outside the trial.
Limit handlers to pure synthetic MAPLE work. No applications, providers,
mail delivery or external effects. A pool shares memory, code and one
database identity across its threads. Separate trust domains require
separate OS isolation and credentials. A worker ID alone proves neither
host identity nor containment.

## Admission checks

1. Obtain explicit scope for the hosts, window and exercise. Name the
   operator, independent fence verifier and stop authority. Confirm the
   workload owner can monitor production health and halt the lab immediately.
   If the owner cannot spare capacity, defer. Never relax limits to fit.
2. On aroora, require every future MAPLE job to start under
   `systemd-run --user --scope -p Delegate=yes`. Verify the actual scope,
   delegated controllers, descendant placement, effective limits and
   external deadline before work. Delegation alone sets no resource cap.
   Agree and enforce CPU, memory, task, scratch and time limits in advance.
   No privileged fallback, unrelated jobs or persistent services.
3. On the KVM allow **one isolated, low-priority job at a time**, including
   all children. Use the [previous limits](../qa/two-host-history.md) as
   upper bounds. Require one-minute load below 10 and at least 4 GiB
   available memory. Verify at most half of one CPU, 512 MiB RAM, zero
   swap, 48 tasks, 256 MiB private scratch and 240 seconds total including
   shutdown. Confirm the scratch mount itself and loopback-only access.
   Require an approved private transport compatible with those restrictions.
   If replication or cleanup cannot fit, defer the exercise. Never fence
   the production host or modify its services to make a test possible.
4. For later private installation use an empty non-root virtual environment
   per host, outside the checkout, with owner-only files and `umask 077`.
   Verify the wheel, matching site tools and complete dependency wheelhouse
   against independently retained SHA-256 pins. Install from verified local
   files only with package indexes disabled. Check the imported package
   path, version and dependencies. Require the [offline preflight](../site-preflight.md)
   for all three roles with one fresh exercise ID, synchronized clocks and
   matching Linux PostgreSQL builds. Missing or stale evidence blocks entry.
5. Independently verify storage, replication compatibility and private
   routes. Require hostname-verified TLS, SCRAM, separate owner, sender,
   runner and restricted replication identities. Use local secret stores.
   Keep secrets out of commands, evidence and the kit. Test rejection of
   invalid identity before admission. Confirm control of a fence specific
   to the disposable writer before considering a handoff.

## Trial sequence

- **Worker exercise.** Use a fresh synthetic workspace and fixed workflow
  version. Start one pool process on each Linux host with distinct prefixes,
  one slot each, and separate stop events. Record registration before
  submission. Wait through idle polls, submit a bounded pair of independent
  tasks with distinct keys and retain receipts on the Mac. Check each
  worker's claim and completion from history. Record actual overlap only
  if observed. If one pool took both tasks, cross-host execution remains
  unproved. Drain both pools, verify withdrawal, queue one more task, then
  start a replacement under a fresh prefix on aroora. Verify its original
  IDs and result. End the KVM job and confirm cleanup before another job.
- **Handoff exercise.** Use a new exercise and the
  [three-host procedure](../site-qualification.md). Confirm synchronous
  replication, stop all workers, submit one task and retain its queued
  receipt. Freeze admission, disable reconnects and restarts, drain writers,
  and record cluster identity, timeline and final flushed WAL position.
  Require standby replay through that position. A separate verifier must
  confirm through independent infrastructure controls that the old lab
  writer cannot run or write its storage, including after restart. Record
  target, control action, UTC time, verifier and positive readback. A lost
  connection, lease timeout, stopped process or empty registry cannot prove
  this. If the only available fence affects unrelated services, abort.
- **Recovery.** Keep the old writer fenced. Only after independent proof
  and the incident lead's explicit decision may the approved controller
  promote the lab peer. Verify the changed timeline and sole writable
  authority. [Reconcile](../enterprise-reconciliation.md) receipts, grants,
  audit continuity and retired-login refusal before starting the recovery
  pool. Verify the exact result and replay the original key on the confirmed
  writer. Require one run and one task for that submission. Drain again.
  Leave the former timeline offline. Rebuilding redundancy is separate.

## Stop and evidence checklist

Stop admission on any failed check, production degradation, lost monitoring,
limit breach, deadline risk, incorrect result, uncertain commit, unexpected
registration, replication gap or doubtful fence. Set each pool's stop event,
allow admitted work to drain within the remaining budget, then verify
withdrawal. A blocked handler can outlive that request. Use the independent
deadline to stop only the isolated job. Treat interrupted operations as
unresolved. Preserve both timelines, keep dispatch closed and escalate to
the owner for reconciliation before any retry, restart or promotion.

- [ ] Save private, redacted exercise reports with artifact hashes, OS and
      runtime versions, approved scope, effective caps and initial health.
- [ ] Correlate process and worker IDs, registrations, claims, lease
      attempts, receipts, verified results and withdrawal. Count missing,
      extra and conflicting records separately. Require zero discrepancies.
- [ ] Record UTC and observer elapsed times for submission, freeze, replay,
      fence, promotion and recovery where applicable. Retain WAL positions,
      timelines, independent fence proof and reconciliation outcomes.
- [ ] Record failures, timeouts, peak memory, CPU use, OOM events and host
      health. Verify lab scopes, children, listeners and private transports
      stopped, with production health checked by the owner. Preserve evidence
      privately. Do not delete data or restart a former writer.
- [ ] Report each exercise separately as passed, failed or unrun. Neither a
      local rehearsal nor a short memory-backed trial proves independent
      power-loss durability, sustained capacity or production readiness.
