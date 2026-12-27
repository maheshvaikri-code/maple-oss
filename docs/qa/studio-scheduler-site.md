# Phase 21 • Worker handoff evidence

December 27, 2026. Tested 3136005. The operator authorized one monitored capped KVM worker and MAPLE-only scoped aroora checks. No remote database or other service was installed or promoted.

## Method

The Mac ran a fresh local PostgreSQL scheduler, one MAPLE Agent per worker label and an in-memory MAPLE requester. A private site harness launched fixed Python responders over SSH with existing host pins, explicit identity, no agent forwarding and batch mode. Each worker checked its own effective restrictions before reporting readiness. This uses embedded channels because both sites require their own systemd wrappers. The generic CLI worker launcher was tested independently on loopback.

Each run scheduled 12 square jobs, one slot per host, a quota matching the number of hosts and two attempts. After its first verified reply, the first worker received EOF and exited cleanly. The next assignment detected the missing process, quarantined that host and moved the task to another eligible host. The harness asserted all jobs succeeded, all hosts handled work and exactly one task moved to a different host. This exercises worker loss after a clean exit. It does not simulate a network partition or a power failure.

## Local and paired rehearsal

~~~text
admitted local
admitted peer
admitted west
{'revision': 7, 'quarantined': 1, 'queued': 0, 'running': 0, 'done': 12, 'failed': 0} {'local': 1, 'peer': 6, 'west': 5} retried [['local', 'peer']]
local 0
peer 0
west 0
aroora
Python 3.14.4
admitted local
admitted aroora
{'revision': 12, 'quarantined': 1, 'queued': 0, 'running': 0, 'done': 12, 'failed': 0} {'local': 11, 'aroora': 1} retried [['aroora', 'local']]
local 0
aroora 0
~~~

## Monitored trial

Aroora used systemd-run --user --scope -p Delegate=yes with a 45 second deadline and nice 15. The KVM had one DynamicUser unit with nice 19, private loopback networking, read-only system protection, protected home, no new privileges, 64 MiB dedicated scratch, a 45 second runtime and five seconds stop allowance. Both clients verified CPU at most half a core, 128 MiB memory, no swap, 16 tasks and non-root execution. File growth limit was zero.

The preflight and withdrawal checks required the expected KVM hostname, one-minute load below 10, at least 4 GiB available and no overlapping MAPLE unit. Hostnames and process IDs are omitted below. The three load averages and available memory surround the captured run.

~~~text
4.77 5.14 4.97
MemAvailable:   41144440 kB
capacity-ok
admitted local
admitted aroora
admitted kvm
{'revision': 7, 'quarantined': 1, 'queued': 0, 'running': 0, 'done': 12, 'failed': 0} {'local': 5, 'aroora': 1, 'kvm': 6} retried [['aroora', 'kvm']]
local 0
aroora 0
kvm 0
4.94 5.18 4.98
MemAvailable:   41097320 kB
capacity-ok
~~~

The owner was notified that monitoring could end. No further KVM job ran. Quarantine belongs to the temporary scheduler batch. The Linux systems were left running. This qualifies worker handoff, with controller and database on the Mac. It does not establish independent physical scheduler takeover, production capacity or an OS sandbox for arbitrary handlers.
