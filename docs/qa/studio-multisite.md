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
