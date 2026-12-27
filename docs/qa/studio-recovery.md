# Phase 23 • Recovery qualification

27 December 2026 · Base c6c73cf · Private checkout only

## Implementation history

The [brief](../briefs/studio-recovery.md) and [decision](../adr/241-studio-recovery.md) separate three failures that the previous physical exercise could not distinguish. The [plan](../plans/studio-recovery.md) split the work into the disposable replica, source verification, gateway integration and README coverage. The code reviewer and security reviewer covered 53c0470. Only documentation changed between that revision and the archive tested below.

- The first gateway test caught a macOS runtime environment entry despite an empty launch environment. The worker now allows only the system encoding entries at startup and clears them before processing. A contaminated worker must exit before reading a request.
- The first recovery run exercised two batches per case, with a verified but unsettled job as the failure point. The writer scenario kept the answer through promotion. The other two scenarios replayed the job on the other worker. An exact resubmission did not create another job.
- The [independent review](../reviews/studio-recovery.md) includes an injected mismatch after fencing. [Independent QA](studio-recovery-independent.md) includes process limits and two separately verified builds. [Security](studio-recovery-security.md) records reviewed scanner results, the cached advisory cutoff and the trusted-account limitation.

## Archive and execution

Ran the shell block from the [operator guide](../studio-recovery.md). A second extraction compared equal to the checkout across 2,596 tracked files. The revision and uncompressed tar SHA-256 are followed by actual output from the documented verification and drill.

~~~text
33e256f32445656db79aa72266a11a1fdbd3888b
fb8063f607adc42e8186b82783c8f2530e1be00bcab4495b5790b1d617fcc97a
{"done": 12, "drain_seconds": 5.371, "epoch": 2, "events": 3, "mode": "gateway", "promoted": false, "retried": 1}
{"done": 12, "drain_seconds": 0.571, "epoch": 1, "events": 3, "mode": "writer", "promoted": true, "retried": 0}
{"done": 12, "drain_seconds": 5.357, "epoch": 2, "events": 3, "mode": "combined", "promoted": true, "retried": 1}
~~~

The reported times include remaining queue execution. The gateway and combined intervals start after the original process exits, while writer timing starts before the first dispatch. These are individual Mac measurements of synthetic work.

## Physical site boundary

The operator requires a fresh monitoring window for each production-hosted KVM job. A local rehearsal used the same fixed worker payload and verified the digest of the site wrapper at admission. The first line identifies the worker alone. Both admission lines include the additional resource checks. Both workers were local.

~~~text
worker sha256 6888360a59cb3a6def0a6a034f0c4850243bd3150652ef18ceaf2ecc1a809f2a
admitted peer 39a1ca1209d797cc9107c3e3ebf5f689923a18803ad16476dd917df2927f69b0
admitted local 39a1ca1209d797cc9107c3e3ebf5f689923a18803ad16476dd917df2927f69b0
worker exits [0, 0]
{'mode': 'combined', 'promoted': True, 'epoch': 2, 'done': 12, 'retried': 1, 'events': 3, 'drain_seconds': 5.334}
~~~

## Monitored three-host exercise

The operator authorized a single capped synthetic KVM job and MAPLE-only scoped aroora checks. A fresh extraction verified the revision and archive digest above before execution. The private site harness used pinned SSH with forwarding disabled. It checked both full worker command digests against the local rehearsal. The supervisor retained the same two worker pipes across the simulated gateway crash. The first verified answer came from aroora. The abandoned reservation moved to the KVM after local writer promotion. The drill checked the exact host and attempts of every job, stale settlement refusal, pending credential review and idempotent resubmission.

The Mac held both gateway processes, both databases and the MAPLE agents. The two Linux hosts ran the fixed arithmetic interpreters. This qualifies cross-host work during local process and database recovery. It does not qualify losing the Mac, a remote database writer, a production partition or failover of an entire site.

The initial KVM load check required a one-minute load below 10, at least 4 GiB available and no overlapping MAPLE unit. Each non-root worker verified a cgroup CPU limit of half a CPU, 128 MiB memory, zero swap and 16 tasks before admission. Both had a 45-second lifetime limit. Aroora used systemd-run --user --scope -p Delegate=yes and nice 15. KVM used a transient dynamic user with nice 19, no new privileges, private loopback-only networking, protected home and system paths and the dedicated 64 MiB temporary mount. The monitored window ended after both processes exited and the KVM passed the no-overlap check again. No further job is authorized under that window.

Output includes preflight, private harness SHA-256, site trial and postflight. Hostname, process identifiers and the local harness path are omitted.

~~~text
4.15 4.73 4.89
MemAvailable:   41073512 kB
capacity-ok
cf675c296c4ca3f8b3559af71a10ba9e68189d538529984718156004e15666be
worker sha256 6888360a59cb3a6def0a6a034f0c4850243bd3150652ef18ceaf2ecc1a809f2a
admitted aroora 39a1ca1209d797cc9107c3e3ebf5f689923a18803ad16476dd917df2927f69b0
admitted kvm 39a1ca1209d797cc9107c3e3ebf5f689923a18803ad16476dd917df2927f69b0
worker exits [0, 0]
{'mode': 'combined', 'promoted': True, 'epoch': 2, 'done': 12, 'retried': 1, 'events': 3, 'drain_seconds': 5.597}
4.16 4.70 4.87
MemAvailable:   41071920 kB
capacity-ok
~~~

## Verification

README inspection covered all enterprise phases, Harness, mailbox, Web, Bot, Observe, Connect, human review, graph workflows, Studio and core operations. The documentation worker ran all 12 fenced Python examples, checked the offline catalog and resolved 245 local link targets. External services were not exercised.

Black, isort, mypy with explicit package bases and fatal Flake8 checks on nine Python files. README section check and outgoing secret scan.

~~~text
All done! ✨ 🍰 ✨
9 files would be left unchanged.
Success: no issues found in 9 source files
0
README has all 5 required sections
Secret scan clean across 6 commit(s).
~~~

Full pytest suite from verified archive 33e256f, using Python 3.12, disposable PostgreSQL 17, loopback NATS and the harness drill. The final line is a separate overlapping run of serialization and broker configuration with complementary optional dependencies. Two transport cases require a capability those transports do not advertise.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6177 passed, 7 skipped, 5 subtests passed in 360.13s (0:06:00)
51 passed in 0.39s
~~~
