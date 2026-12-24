# Three-host exercise history · December 24, 2026 CST

- 07:54. Pinned SSH connections verified each Linux identity. Both
  clocks reported synchronization. Linux hosts agreed on x86_64, Python
  3.14.4 and all four PostgreSQL 18.7 tools. Aroora reported delegated
  scopes and effective resource controls. The KVM reported load 4.31,
  42,204,376 KiB available memory and no prior lab unit.
- 07:57. Initial three-host preflight passed. Dispatch and replay worked
  but my temporary final assertion counted all registry rows as active.
  It failed after withdrawal. The implementation of withdraw_agent sets
  expiry and preserves history. No product code or existing test changed.
- 08:03. A fresh trial checked all three exact expired agent IDs and
  principals plus zero active rows. It passed. Both units and the SSH
  connections were gone before the next exercise.
- 08:04. The operator authorized a separate fence implementation. The
  scoped user can use KVM. Unprivileged namespace creation was unavailable.
  Used a dedicated QEMU process and a private boot image. The host boot
  kernel was root-only. Downloaded the matching signed Ubuntu kernel
  package into the MAPLE scratch area and checked its SHA-256 against
  the system package index. No host installation. Built the minimal
  guest from system PostgreSQL, libraries and BusyBox. The first guest
  could not run its non-root shell under restrictive image permissions.
  Fixed permissions inside the private image. Fresh initdb succeeded in
  the C locale with a missing locale utility warning.
- 08:05–08:06. Two fence checks failed at process disappearance. The
  supervisor had waited for verification before reaping its child. A
  shell edit intended to fix this failed before the second launch.
  A concurrent reaper resolved the circular wait. VM3 passed. External
  review recommended stronger target binding. The replication controller
  additionally checks the exact scope basename, guest UUID, expected
  QMP endpoint, kernel-reported peer PID and UID, exact loopback forward
  and complete boolean readback. Each trial uses its own fresh identity.
- 08:12. First synchronous streaming rehearsal ran on a new primary VM.
  The peer matched three queued statuses at 0/3020CA8 after guest
  destruction. It stayed in recovery. The operator subsequently approved
  promotion of a fresh disposable KVM lab only after all checks pass.
- 08:15. An independently authored verifier checked the primary through
  a separate read-only scope before and after fencing. The new exercise
  disabled application logins and pinned every MAPLE table. The verification
  rehearsal matched three receipts at 0/3027B10 and ended in recovery.
- 08:16. Applied final review conditions before the promotion exercise.
  The launcher rejects optimized execution. The immutable target record is
  shared between verification and the stop command. SSH connection sharing
  is disabled. Each attempt requires a fresh report set, matching database
  identity, new guest UUID and fresh observer ledger.
- 08:16–08:17. Handoff h1 passed preconditions. The operator's temporary
  KVM standby became writable on timeline 2 at 0/3027B10. The retired
  login failed as required. Recovery verified the original task, receipt,
  result, history and replay three times. **Incomplete exercise.** My final
  discovery call used the database owner without a MAPLE discovery grant.
  It returned FORBIDDEN. The controller closed its stream and the peer
  reported a JSON decode error at EOF. Final counts and the normal stop
  handshake were unverified. Both units were inactive and absent, with
  zero trial SSH clients. Neither database was reused.
- 08:18. Checked discover_agents in maple/durable/registry.py. Changed only
  the controller's final discovery caller to the already granted submitter
  and added a count confirmation line. Security review accepted a fresh
  isolated run with the same gates. No new grants, product edits, or
  relaxation of the empty discovery assertion.
- 08:18:38–08:19:13. Handoff h2 passed in 35.522 s including setup and
  shutdown. Fresh UUID, cluster, reports and ledger. Fenced at 14:19:02 UTC.
  Three receipts at 0/3027B10, timeline 1 to 2. Original keys replayed
  without new events. Empty discovery, three successful runs, three tasks,
  fifteen events. Both units absent and inactive, zero trial SSH clients,
  post-run KVM load 5.08. Only the private VM build area remains on
  aroora. See the [evidence](three-host-pools.md) for limits and caveats.
