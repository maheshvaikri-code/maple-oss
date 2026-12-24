# Three-host MAPLE qualification · 24 December 2026

Candidate `2.3.0.dev0+gf29a873` · [brief](../briefs/three-host-pools.md) ·
[work history](three-host-history.md) · [site plan](../plans/pool-site.md)

## Pool dispatch

The Mac (Darwin arm64, Python 3.12) retained receipts and submitted pure
echo work. Both x86_64 Linux systems used Python 3.14 and PostgreSQL
18.7 tools. Preflight matched three distinct identities to one wheel.
During d2 the local Linux database held simultaneous claims by one worker
on each Linux machine. The two workers used different logins and held
their claims until released. After drain, a new local process picked up
the third queued task. All three results, effect keys and receipt replays
matched. The server also confirmed intentional login failure.

Selected d2 output

```text
concurrent lease owners ['local', 'remote']
concurrent lease owners ['replacement']
{'expired_identities': [['local-1', 'runner', True], ['remote-1', 'cloud', True], ['replacement-1', 'runner', True]]}
{'counts': [3, 3, 3, 0], 'failed_login_confirmed': True}
trial complete 26.725
```

## Independent writer exclusion

The operator authorized only a disposable lab standby after positive
fencing and matching receipts and WAL. The earlier [design review](three-host-fencing.md)
and [VM review](three-host-vm-security.md) record the initial blockers
and subsequent decisions. The first rehearsal r1 stayed in recovery at
`0/3020CA8`. The stronger g1 rehearsal stayed in recovery at `0/3027B10`.
The first promotion h1 recovered three tasks but failed the last probe.
The [history](three-host-history.md) explains the authorization error.

## Corrected handoff h2 · passed

A new diskless 384 MiB guest on aroora started an empty PostgreSQL
cluster in 160 MiB of private guest tmpfs. The cloud KVM ran one
disposable physical standby. TLS streaming and the base backup were
verified. After three queued admissions, the controller disabled worker
and submitter logins, checked for sessions and prepared transactions,
and compared all MAPLE tables and grants. The observer kept the ledger
outside both databases. The standby initially refused readiness.

Selected h2 output in execution order

```text
frozen roles, all tables pinned be3e3a715ce7228aa016ee6a8de0089bf7213502c3b5a9bf3002907aa535ff9e
independent verifier before 1798121940 True
flush 0/3027B10 timeline 1 cluster 24d711f95374619b
{'before': {'replay_lsn': '0/3027B10', 'received_lsn': '0/3027B10', 'receipts': 3, 'blockers': ['FENCE_UNCONFIRMED']}}
fence readback {'vm_identity': True, 'no_block_devices': True, 'paused': True, 'pidfd_exit': True, 'monitor_absent': True, 'port_closed': True}
fence UTC 2026-12-24T14:19:02Z
{'hypervisor_reaped': True}
{'clean': True, 'cpu_usec': 2453239, 'peak': 536137728, 'oom': 0, 'load': 1.30712890625}
independent verifier after 1798121942 True
{'after': {'replay_lsn': '0/3027B10', 'received_lsn': '0/3027B10', 'receipts': 3, 'blockers': []}}
promotion gates satisfied
{'promoted': 2, 'parent': 1, 'fork': '0/3027B10'}
independent verifier after 1798121946 True
{'retired_refused': True}
recovery pool drained 3
original run, task, key, history and replay verified 0
original run, task, key, history and replay verified 1
original run, task, key, history and replay verified 2
empty discovery, 3 runs, 3 tasks, 15 events
{'confirmed_success': 3}
{'stopped': True}
{'clean': True, 'cpu_usec': 10319250, 'peak': 208457728, 'oom': 0, 'load': 5.263671875}
trial complete 35.522
```

The independent verifier used a separate SSH session and implementation
on the same trusted Linux account. The fence bound the exact VM, scope,
monitor peer and process, stopped the vCPUs, then waited for QEMU to
exit. No guest disk, shared database volume or restart service existed.
Process, scope, private directory, monitor and listener disappearance
were checked. The expected tunnel refusal during teardown is retained
in the private transcript. The controller checked exclusion again after
promotion, including server evidence for the disabled retired login.
Only the submitter and runner resumed application access. A separate
Mac process completed the original queued tasks. Each history contained
accepted, queued, claimed, completed and succeeded in order. Resubmitting
the same keys preserved run IDs, histories and results.

## Limits and teardown

| Job | CPU limit | Memory | Tasks | Deadline | d2 peak bytes | h2 peak bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| aroora delegated user scope | 1 CPU | 768 MiB | 64 | 420 s | 228646912 | 536137728 |
| Cloud dynamic user | 0.5 CPU | 512 MiB | 48 | 240 s | 127021056 | 208457728 |

No OOM events in d2 or h2. Sequential KVM jobs used 256 MiB private
scratch, zero swap allowance and a startup check for load below 10 and
at least 4 GiB available. Final status for each named unit and local
transport count after h2

```text
LoadState=not-found
ActiveState=inactive
LoadState=not-found
ActiveState=inactive
trial ssh processes 0
```

Aroora stayed on. The 194 MiB private scratch area retains the guest
template, build inputs and smoke artifacts in host tmpfs. The old writer's
data existed only inside the exited guest. No production health assessment
or changes to existing workloads were part of this trial.

## Artifact pins · SHA-256

- Wheel `fa49183756cbbf4a3d2c6131424ca22841bd86886874b4d2fa89f2d42ff9e1d7`
- Linux kit `b9042ca9073ae9c3ba32fe3bc126a4858d0ef4dd02ff1562aa51f83e93a31fb6`
- Boot archive `bf314291e5dae8a7cd67e38eefedb62d03e35c7b62172b49219312bdf89a0a7f`
- Independent verifier `92dd5276473c590db927fde3d7e16bf01e007e2f6b37514f88ee42cf950df309`

## What remains open

The Mac coordinated admission, tunnels and verification. It can share
power or connectivity with aroora. This trusted setup cannot establish
administrative independence, persistent media survival, automatic
failover, in-flight external effect safety, a recovery SLA or sustained
throughput. The lab ended without a running replica pair. Production
work requires separate authority, durable storage, restoration of
redundancy, testing of partitions and unplanned outages, and the
deferred 24-hour full-rate soak.
