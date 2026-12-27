# Multi-site recovery evidence • 27 December 2026

## Local qualification

The [brief](../briefs/studio-multisite.md) starts from Phase 23 at 49f76d4. The new tests and private tools are in e446ea8, 4c843a0, 1b3a17c and aea08b3. See the [code review](../reviews/studio-multisite.md), [security review](studio-multisite-security.md) and [independent tests](studio-multisite-independent.md).

Verified source archive for aea08b30a2b196d8fe5681238f3e7fc57b398860, SHA-256 below. The full Python suite ran from the extracted tree with PostgreSQL 17 on a private Unix socket, loopback NATS, MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. Used pytest with `-q -o addopts= -rs`. This run measured outcomes without coverage. The database and broker were stopped afterwards.

```text
b76c64739e8f5bea99353d44b33ff2f52d8ccd49db13078fd9680bc143fd5131
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6211 passed, 7 skipped, 5 subtests passed in 383.87s (0:06:23)
```

Black, isort, mypy with explicit package bases and flake8 E9,F63,F7,F82 on the eight changed Python files, then the local drill produced the following output. The [documented command](../studio-multisite.md) also ran from a fresh archive at b5487d6 with the same JSON result.

```text
All done! ✨ 🍰 ✨
8 files would be left unchanged.
Success: no issues found in 8 source files
0
{"handoffs": [["prepare", "verify_before", "fence", "verify_fenced", "promote", "verify_promoted", "reopen"], ["prepare", "verify_before", "fence", "verify_fenced", "promote", "verify_promoted", "reopen"]], "rebuilt": {"done": 12, "epoch": 3, "generation": 2}, "recovery": {"done": 12, "epoch": 2, "retried": 1}, "timelines": [1, 2, 3]}
```

The second handoff checks an already drained pool after a stopped copy. Only the first handoff transfers unsettled work. Each new local exercise uses new temporary PostgreSQL state and simulated approval. The separate witness tests cover interrupted steps and rejection of repeated IDs.

## Physical work history

The operator limited the exercise to a synthetic diskless guest, a monitored temporary standby and a conditional promotion. No existing VM, database, service or container was a target. The Mac used a private site wrapper outside the repository. Both Linux endpoints reported Python 3.14.4 and PostgreSQL 18.7 with synchronized clocks. The verified archive above supplied the tools and the local offline wheel build. The kit included the previously pinned Linux dependency wheels.

| Artifact | SHA-256 |
| --- | --- |
| Lab wheel | `fbebbc19990ebb856d65914fb7372b104e0d1b95c6bead59b5319533635cdaa9` |
| Site kit | `e1bcf9ac167f0170574984d32a6f1e6a6d03b80872a27a9bc060f4412df29b2b` |

1. The prior volatile guest image was absent. Used scoped MAPLE-only tmpfs scratch and the matching Ubuntu kernel package checked against the system package index. Extracted it without host installation. Rebuilt the diskless guest with PostgreSQL and BusyBox, corrected guest read permissions before boot, then pinned the kernel and base image.
2. The first scoped rehearsal stopped before boot because the private controller called a helper before defining it. Corrected the order. The next rehearsal ran the actual primary gateway and checked the guest externally with a separate delegated process. Selected output follows.

```text
primary timeline 1
gateway exited
independent verifier before 1798410763 True
fence readback {'vm_identity': True, 'no_block_devices': True, 'paused': True, 'pidfd_exit': True, 'monitor_absent': True, 'port_closed': True}
fence UTC 2026-12-27T22:32:43Z
{'hypervisor_reaped': True}
{'clean': True, 'cpu_usec': 2967405, 'peak': 588460032, 'oom': 0, 'load': 0.185546875}
independent verifier after 1798410764 True
```

3. Initial KVM preflight measured one-minute load 5.77 and 41,045,628 KiB available. The dynamic user could not create a work directory on a root-owned mode 0700 tmpfs. The controller failed closed before either database started. No promotion. The KVM had no active MAPLE unit afterwards. A scoped cleanup check on aroora timed out on SSH, then a fresh scoped query confirmed the unit was absent and the image hash unchanged. Prepared a private namespace mount with the sticky bit and an owner-only work directory. The original authorization was consumed.

```text
PermissionError: [Errno 13] Permission denied: '/tmp/maple/maple-e72_1tsa'
```

4. The independent site review caught a callback that shadowed the pre-handoff receipts. Renamed the callback, checked for collisions, and changed the launcher to check the kernel and memory-backed base image before launch. The Mac retains the single-use record in an owner-only witness directory outside temporary storage. The verifier checks the guest and host state. Database identity and timeline are supplied by the observing controller, which checks them separately against the database.
5. The operator approved one monitored replacement. One-minute load was 6.66 with 41,066,140 KiB available. The dynamic service used 50% of one CPU, 512 MiB memory, zero swap, 48 tasks, 256 MiB temporary scratch and a 225-second deadline plus eight seconds for shutdown. Checks confirmed the work directory was owned by the effective account with mode 0700. Selected output follows.

```text
ActiveState=active
RuntimeMaxUSec=3min 45s
CPUQuotaPerSecUSec=500ms
IPAddressAllow=127.0.0.0/8 ::1/128
IPAddressDeny=::/0 0.0.0.0/0
DynamicUser=yes
preflight_passed 2.2.0
primary timeline 1
verified base backup and cluster identity
synchronous streaming with TLS confirmed
primary gateway exited, epoch 1
RuntimeError: Handoff interrupted at prepare
claimed
failed prepare
```

No promotion request was sent. Both controllers logged EOF while closing. Confirmed the KVM unit, delegated scope and guest PID absent. A scoped diagnostic transfer timed out before launch. With SSH keepalives the next diagnostic reproduced a missing timezone in the minimal guest. Added UTC data, pinned the new image and rehearsed with a read-only PostgreSQL 18 peer in another delegated scope on the same Linux host. The initial comparison caught WAL movement after capture. Retained strict equality and added a checkpoint, preliminary reads and an insert versus flush check before sealing the target.

```text
SQLSTATE 22023 invalid value for parameter "TimeZone": "UTC"
flush 0/30A8000 timeline 1 cluster e215cb72a9ca4536
{'before': {'replay_lsn': '0/30A9C38', 'received_lsn': '0/30A9C38', 'receipts': 3, 'blockers': ['FENCE_UNCONFIRMED']}}
```

6. Same-host PostgreSQL 18 comparison with the corrected image and stable target passed. The independent verifier saw the guest before shutdown and confirmed absence afterwards. The standby lost its replication connection when the old VM exited. Both copies of the frozen state were compared before fencing and the surviving copy was checked again afterwards. This rehearsal stopped without a promotion command.

```text
independent verifier before 1798412084 True
flush 0/30AC5B8 timeline 1 cluster dc61d4ba76b3bf1c
{'before': {'replay_lsn': '0/30AC5B8', 'received_lsn': '0/30AC5B8', 'receipts': 3, 'blockers': ['FENCE_UNCONFIRMED']}}
fence readback {'vm_identity': True, 'no_block_devices': True, 'paused': True, 'pidfd_exit': True, 'monitor_absent': True, 'port_closed': True}
fence UTC 2026-12-27T22:54:45Z
{'hypervisor_reaped': True}
{'clean': True, 'cpu_usec': 3707218, 'peak': 569659392, 'oom': 0, 'load': 0.322265625}
independent verifier after 1798412086 True
{'after': {'replay_lsn': '0/30AC5B8', 'received_lsn': '0/30AC5B8', 'receipts': 3, 'blockers': []}}
same host rehearsal, parity verified, no promotion
{'stopped': True}
{'clean': True, 'cpu_usec': 1201446, 'peak': 197062656, 'oom': 0, 'load': 0.322265625}
```

7. The independent reviewer checked the revised private controller and same-host results. No open code blocker for supervised disposable use. All 235 Python files in the installed lab wheel and 82 tool sources matched the tested archive. The pinned site kit and verifier hashes matched. Checked the spent replacement ID using inert callbacks. This test ran on the Mac and left the original record intact.

```text
Witness unavailable or approval already used
Recorded failed claim unchanged. Callbacks: 0
```

The site verifier and launcher use distinct processes and scopes under the same trusted account. This proves exclusion of the specific disposable process under those assumptions. It offers no protection against a compromised hypervisor, account or controller.

## Final three-host handoff

**Passed for one supervised synthetic exercise on 27 December 2026.** The operator authorized one additional monitored KVM unit under the existing conditional lab promotion rules. An initial aroora SSH preflight timed out. A fresh delegated check with SSH keepalives confirmed the correct host, no prior VM scope, access to KVM and the pinned UTC-capable image. Both clocks reported synchronization. The Mac compared the controller manifest, then ran one fresh exercise against the same aea08b3 kit. Both Linux hosts reported PostgreSQL 18.7 and Python 3.14.

One-minute KVM load was 5.47 before launch with 41,099,884 KiB available. Service readback and selected controller output follow. Times following UTC timestamps are elapsed seconds from controller start. The SSH forwarding refusal followed the shutdown of the source VM. Independent process and storage checks established the fence.

```text
ActiveState=active
RuntimeMaxUSec=3min 45s
CPUQuotaPerSecUSec=500ms
MemoryMax=536870912
TasksMax=48
IPAddressAllow=127.0.0.0/8 ::1/128
IPAddressDeny=::/0 0.0.0.0/0
DynamicUser=yes
preflight_passed 2.2.0
primary timeline 1
verified base backup and cluster identity
synchronous streaming with TLS confirmed
submission 2026-12-27T23:11:39Z 22.79
primary gateway exited, epoch 1
freeze 2026-12-27T23:11:44Z 27.417
independent verifier before 1798413107 True
flush 0/30AC600 timeline 1 cluster 22006b05112550b0
{'before': {'replay_lsn': '0/30AC600', 'received_lsn': '0/30AC600', 'receipts': 3, 'blockers': ['FENCE_UNCONFIRMED']}}
replay 2026-12-27T23:11:48Z 32.115
fence readback {'vm_identity': True, 'no_block_devices': True, 'paused': True, 'pidfd_exit': True, 'monitor_absent': True, 'port_closed': True}
fence UTC 2026-12-27T23:11:49Z
{'hypervisor_reaped': True}
{'clean': True, 'cpu_usec': 3751644, 'peak': 570531840, 'oom': 0, 'load': 0.29150390625}
channel 2: open failed: connect failed: Connection refused
independent verifier after 1798413109 True
{'after': {'replay_lsn': '0/30AC600', 'received_lsn': '0/30AC600', 'receipts': 3, 'blockers': []}}
replay 2026-12-27T23:11:51Z 34.89
promotion gates satisfied
promotion requested 2026-12-27T23:11:52Z 35.372
{'promoted': 2, 'parent': 1, 'fork': '0/30AC600'}
independent verifier after 1798413114 True
{'retired_refused': True}
{'done': 12, 'retried': 1, 'epoch': 2}
resumed 2026-12-27T23:12:08Z 52.095
recovery pool drained 3
original run, task, key, history and replay verified 0
original run, task, key, history and replay verified 1
original run, task, key, history and replay verified 2
empty discovery, 3 runs, 3 tasks, 15 events
reconciled 2026-12-27T23:12:16Z 59.441
{'confirmed_success': 3}
{'stopped': True}
{'clean': True, 'cpu_usec': 18996216, 'peak': 261697536, 'oom': 0, 'load': 5.869140625}
{'steps': ['prepare', 'verify_before', 'fence', 'verify_fenced', 'promote', 'verify_promoted', 'reopen']}
trial complete 60.703
```

The writer and standby matched at `0/30AC600`. The standby had all three receipts before fencing and retained them after loss of the source. The new timeline forked at that exact position. The gateway reported 12 completions, one retry and epoch 2. The [pinned gateway code](../../tools/_studio_regional_gateway.py) requires a matching unsettled reservation, refusal of stale settlement and credential generation 2 to return this result. The transcript does not independently log each of those checks. The Mac runner separately reconciled the three durable workflows with their original IDs, task keys and histories. All three replay checks passed.

Freeze to confirmation of the completed resident batch took 24.678 seconds. Freeze to full workflow reconciliation took 32.024 seconds. These are observations from one run. They include verification work and do not establish a recovery objective.

The controller exited successfully. The subsequent KVM check found no MAPLE unit and showed load 5.96 and 41,097,276 KiB available. A separate delegated check found neither the VM PID nor its scope. Both temporary work directories reported cleanup. Reusable boot image files remained in MAPLE-only volatile scratch on aroora. No production telemetry was collected.

The witness record contained the exclusive claim and all seven completed steps. Post-run checks correlated three distinct host reports with the same exercise and wheel, one pre-fence and two post-fence attestations. The private evidence manifest SHA-256 is `df9fb7a18d5ca63f2c642af0abeec9c3901a8ef188d0d8411a6901c6722a00e8`. Keep the evidence private. The approval is spent.

[Independent site review](studio-multisite-site-review.md) covers the recorded handoff. After the run, the four Phase 24 test files ran again from the verified candidate with disposable PostgreSQL 17. Pytest emitted a deprecation warning about the default asyncio fixture loop scope.

```text
..................................                                       [100%]
34 passed in 26.23s
```
