# Phase 20 • Private site rehearsal

December 27, 2026. The operator authorized monitoring one capped KVM client and scoped aroora checks. A local three-client rehearsal preceded the Mac and aroora pair. The KVM admission check verified the expected hostname, no overlapping MAPLE units, one-minute load below 10 and at least 4 GiB available. Only one KVM unit ran. The operator was notified when it finished.

## Execution

The Mac held the schedule and ledger at 4d936ef. A private site harness bound each host label to one distinct interpreter through local pipes or pinned SSH with forwarding disabled. It required readiness before scheduling. Each remote client checked its cgroup and non-root identity, accepted only the fixed slot program and exchanged bounded arithmetic inputs and replies. The controller checked the expected result for each input. One synthetic tenant, one square slot per host, one attempt and quota equal to host count. Values increased from zero. No task credentials, database access, remote installation or persistent agent service.

Both Linux jobs used half a CPU, 128 MiB memory, zero swap, 16 tasks and a 45 second runtime cap. The aroora unit ran under systemd-run --user --scope -p Delegate=yes. The KVM transient unit used a dynamic user, nice 19, private networking, protected system and home, no new privileges, 64 MiB scratch and five seconds stop allowance. The client checked loopback-only interfaces and the private mount. File size limit was zero.

## Mac and aroora

~~~text
admitted local
admitted aroora
{'revision': 13, 'quarantined': 0, 'queued': 0, 'running': 0, 'done': 24, 'failed': 0} {'local': 12, 'aroora': 12}
local 0
aroora 0
~~~

## KVM admission, three-way exercise and withdrawal

Host identity and process IDs omitted. The lines below retain load averages and available memory from the before and after checks. The final capacity check also required an empty MAPLE unit list.

~~~text
6.44 5.82 5.52
MemAvailable:   41133712 kB
capacity-ok
admitted local
admitted aroora
admitted kvm
{'revision': 13, 'quarantined': 0, 'queued': 0, 'running': 0, 'done': 36, 'failed': 0} {'local': 12, 'aroora': 12, 'kvm': 12}
local 0
aroora 0
kvm 0
6.65 5.87 5.54
MemAvailable:   41127692 kB
capacity-ok
~~~

## Local replay after dispatch fencing and standby changes

~~~text
admitted local
admitted peer
admitted west
{'revision': 13, 'quarantined': 0, 'queued': 0, 'running': 0, 'done': 36, 'failed': 0} {'local': 12, 'peer': 12, 'west': 12}
local 0
peer 0
west 0
~~~

The one authorized remote job predates the queued dispatch fix. Its wave width was three and no takeover occurred. The revised code at 4f84988 ran the same exercise with three local processes only. No physical failover, sustained capacity, production agent execution or remote validation of the revised controller is claimed.
