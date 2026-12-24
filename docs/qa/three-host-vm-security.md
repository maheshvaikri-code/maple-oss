# Three-host lab VM fence · G5 security review

**The trial demonstrates a fence external to the synthetic guest. Promotion
remains blocked.** The host can stop the guest's CPUs and terminate its
hypervisor without cooperation from PostgreSQL, the guest OS or a worker.
The evidence covers one disposable VM. It grants no authority to promote a
replica, set a later run's `writer_fenced` flag or reopen dispatch.

## Evidence and trust boundary

I read the local `vm`, `setup`, `fence`, `vmfunc` and `bootstrap` scripts and
the supplied `vm3` transcript. These are verbatim excerpts from that trial.

```text
fresh diskless guest booted 10047 b963bdb8-ef39-754e-2e39-7933a695a2ca
tls True
fence readback {'vm_identity': True, 'no_block_devices': True, 'paused': True, 'pidfd_exit': True, 'monitor_absent': True, 'port_closed': True}
{'hypervisor_reaped': True}
```

The launcher uses a restricted loopback forward, a private Unix monitor,
a memory-backed boot archive and QEMU's `-no-reboot`. A separate host scope
checks process identity and the guest UUID, queries block devices, pauses
the VM, confirms pause, requests exit and waits on a pidfd. It checks for
process and monitor disappearance and connection refusal. The launcher
separately reports reaping the child. Exit prevents this VM from continuing
writes. A pause or closed port alone would be insufficient.

The conclusion assumes the supplied boot description is accurate. Each
boot initializes a fresh cluster on guest-only tmpfs under `/pg`, with no
restart unit, shared data directory, snapshot or other recoverable copy of
the old writer. Under those conditions a fresh boot cannot resume that
writer. An empty block list alone cannot establish those conditions.
I did not inspect the boot image, hosts, credentials or restart policy,
execute the trial, or audit the toolchain or outgoing history.

## Blockers for a handoff

- **High · Independent verification.** Both scopes rely on the same trusted
  host and account. The controller supplies executable code to `bootstrap`.
  A compromised controller or host could fabricate readback. The transcript
  lacks UTC action time, independent verifier identity and a binding to a
  replicated cluster and timeline. Obtain fresh independent infrastructure
  readback and preserve it outside the temporary scopes for each exercise.
- **High · Target selection.** The monitor path passes a prefix and suffix
  test, and the scope check uses a trial-specific substring. UUID agreement
  does not bind the Unix peer to the process. Before acting again, verify
  the exact expected scope, exercise UUID, monitor and forwarding arguments,
  and match the monitor peer PID to the live pidfd target. Abort on mismatch
  before issuing any stop command.
- **High · Failure handling.** Optimized Python removes assertions, including
  some checks with side effects. The controller's `all(...values())` also
  accepts an empty mapping. Require explicit checks for the full set of
  literal true fields, successful launcher confirmation and scoped cleanup.
  Treat missing, stale or ambiguous evidence and timeouts as unresolved.
  Keep dispatch closed.

The [three-host fencing review](three-host-fencing.md) still governs
draining writers, verifying durable replay, reconciling receipts and
obtaining a separate incident lead decision. This trial tests none of
those conditions. Destruction of volatile storage is suitable only for
the authorized disposable data in this lab.

## Follow-up verification · 24 December 2026

**Accepted as a synthetic guest fence and read-only standby rehearsal.**
I reviewed the revised `vm`, `vmfunc`, `fence`, `peer` and `replicate`
scripts against the local `r1` transcript. This finding supersedes the
initial target-selection and empty-response concerns for that run under
the trusted-host assumptions above. The fence checks the exact scope
basename, QMP argument, loopback mapping and monitor peer PID and UID
before stopping the guest. The controller requires all six named results
to be literal true and records UTC before confirming launcher reaping.
These checks still depend on enabled Python assertions and a trusted
target file. The scope name alone can recur across exercises.

Selected verbatim lines from `r1` follow.

```text
fresh diskless guest booted 10854 6423de30-faa4-ca06-607a-daafe7856ade
primary timeline 1
verified base backup and cluster identity
synchronous streaming with TLS confirmed
frozen 3 queued, flush 0/3020CA8
{'before': {'replay_lsn': '0/3020CA8', 'received_lsn': '0/3020CA8', 'receipts': 3, 'blockers': ['FENCE_UNCONFIRMED']}}
fence readback {'vm_identity': True, 'no_block_devices': True, 'paused': True, 'pidfd_exit': True, 'monitor_absent': True, 'port_closed': True}
fence UTC 2026-12-24T14:12:46Z
{'hypervisor_reaped': True}
{'after': {'replay_lsn': '0/3020CA8', 'received_lsn': '0/3020CA8', 'receipts': 3, 'blockers': []}}
standby receipts match after fence
{'left_in_recovery': True}
{'stopped': True}
```

The peer verifies its backup and system identifier and compares replay
against the sampled flush. The controller checks the three queued statuses
on both sides of the fence. The transcript also records a refused tunnel
connection after exit. The fence evidence rests on hypervisor readback.
The controller supplies the fence and dispatch flags, so a clear readiness
report cannot independently prove either one. Submission ceased by script
sequence. No enforced admission lock, independent verifier account,
candidate timeline ancestry check or all-workspace reconciliation was
demonstrated. The standby stayed in recovery through shutdown.

The separate `d2` transcript records concurrent owners, drain, replacement,
expired identities and a failed login. Selected verbatim lines follow.

```text
concurrent lease owners ['local', 'remote']
registered ['replacement-1']
{'drained': 'replacement'}
empty discovery
{'counts': [3, 3, 3, 0], 'failed_login_confirmed': True}
```

I reviewed only the transcript for that worker exercise. Its results cannot
establish writer exclusion or continuity across a promotion in `r1`.
**Promotion and dispatch reopening remain blocked.** This follow-up was
local evidence review only.

## Conditional decision for a fresh disposable handoff

**G5 security accepts one synthetic promotion attempt within the user's
conditional authorization.** This supersedes the earlier hold only for a
fresh run of the reviewed lab procedure. The earlier transcripts authorize
nothing. Any failed, missing, stale or inconsistent check stops the attempt.
No production promotion, external dispatch or reuse of the old writer is
covered.

I inspected `attest.py`, `handoff`, `promotable`, `vmfunc`, `run.py` and
`fence` locally. This is a pre-execution decision. I did not observe a live
handoff or inspect the external SSH configuration, approval file, guest
image or recovery worker in this review.

- Run without Python optimization. Use a private trusted controller directory,
  the same immutable target bytes for witness and fence, and a fresh SSH
  connection without multiplexing for each witness check. The initial
  `assert __debug__` disappears under optimization. Use an explicit startup
  guard before any action. Both promotion paths already reject optimized
  execution explicitly.
- The separately authored witness checks the process, exact scope membership,
  limits, image file digest, launch arguments, monitor peer, guest UUID and
  absence of block devices. After fencing it requires the process, scope,
  private directory and listener to be gone. The controller checks freshness
  and exercise labels. The database identifier and timeline are supplied by
  the controller and checked through the database paths. The witness shares
  the host account and trusts the launcher to use the reviewed boot contents.
- The controller disables both application logins, checks sessions and grants,
  compares every application table and pins three receipts and the flush
  position. The candidate verifies the backup, cluster, recovery state,
  timeline and unchanged readiness immediately before the exercise-specific
  promotion command. The controller requires approval and fresh fence evidence.
- Before enabling recovery work, require the new writable timeline, correct
  parent and fork point, unchanged table contents, another fence readback
  and explicit server evidence of retired-login refusal. Restrict replay to
  the three synthetic tasks, verify their identities and histories, and
  confirm shutdown and cleanup. Treat uncertain cleanup as unresolved.

## Corrected discovery probe

**G5 security accepts a fresh isolated rerun under the same conditions.**
The operator reports that `h1` promoted and recovered the three tasks,
then failed the owner-account discovery probe and both units cleared.
Keep that attempt recorded as incomplete. I did not observe its teardown.

The local diff from `handoff1` to `handoff` changes the discovery caller
to the existing sender and adds a print after the count assertion.
`maple_v1.discover_agents` in `maple/durable/registry.py` allows the sender's
workspace submitter grant to list all matching workers. The empty-list
assertion and exact run, task and event counts remain intact. No grant
or promotion check changes. Require fresh isolation, admission, fencing,
witness and readiness evidence before promotion and complete the corrected
probe and cleanup before claiming success.
