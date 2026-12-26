# Cross-host governance client trial • 26 December 2026

The operator approved one capped synthetic cloud job and confirmed live
monitoring. This measured the Phase 10 admission path used by Phase 11
operations. Two Linux load clients exchanged sequence numbers and decision
bits with the Mac over separate pinned SSH streams. The Mac ran a distinct
DistributedPolicy instance and local journal per client and one private
PostgreSQL 17 authority. The measured path includes SSH, scheduling, policy
reads, local writes and central acknowledgements. No Linux host ran a database
or received credentials or policy files. No externally reachable port opened.

## Method and limits

- Verified both hostnames and SSH keys with agent forwarding disabled.
  Python 3.14.4 on Linux. A local rehearsal and then one aroora rehearsal
  each produced 24 allows followed by 24 denials.
- Aroora jobs used systemd-run --user --scope -p Delegate=yes. Both clients
  verified effective CPU, memory, swap and PID limits. The scoped client checked
  delegated cgroup access and controllers. The KVM ran one low-priority
  dynamic-user unit with private networking, protected system and home,
  no privilege elevation, private scratch and automatic collection. The client
  checked loopback isolation and its scratch mount. Both workloads used at
  most half a CPU, 128 MiB memory, zero swap, 16 tasks and 45 seconds with
  five extra stop seconds for the KVM. Clients disabled file writes with
  RLIMIT_FSIZE and bytecode output. KVM scratch was capped at 64 MiB.
- Before the single cloud unit, require load below 10, at least 4 GiB free
  capacity and no competing MAPLE unit. Post-job inventory returned no
  matching unit and one-minute load 5.45. The operator was notified.
- Each client sent 48 sequential requests for a synthetic GET on v1/jobs
  under one expiring reader grant. After the first 24 per client, both
  handlers met at a barrier and one published empty grants and rules. Every
  response and local journal version was checked. Central counts had to agree.
  Times use monotonic microseconds. The 95th percentile is sample 46 of 48
  in ascending order. The round trip at the change includes the barrier and
  publication. Server timing covers authorization only.

## Observations

~~~text
5.54 5.34 5.20 2/1276 3241205
MemAvailable:   41312008 kB
capacity-ok
aroora roundtrip_us median p95 max (9043.0, 18356, 41643) server_us (3701.0, 5251, 27346)
kvm roundtrip_us median p95 max (11949.0, 24879, 194725) server_us (3764.0, 6700, 24393)
{'kvm': {'allowed': 24, 'denied': 24}, 'aroora': {'allowed': 24, 'denied': 24}}
~~~

All 96 requests matched the expected version boundary. Client p95 was
18.356 ms on local Linux and 24.879 ms on the cloud KVM. The cloud maximum
was 194.725 ms. This small run does not establish sustained capacity, direct
remote PostgreSQL performance, remote application installation, independent
writer fencing or any production latency guarantee. No production service
change, remote promotion, persistent installation or long soak.
