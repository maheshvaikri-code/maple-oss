# Phase 19 • Synthetic three-host client qualification

27 December 2026. One explicitly monitored KVM job, scoped aroora jobs and the Mac coordinator. Both remote connections used pinned SSH identities with agent forwarding disabled. The Mac rehearsed three processes locally and checked a paired scoped aroora client first. The workload owner held stop authority. Live preflight required the expected host, load below 10, at least 4 GiB available and no other MAPLE unit. The same preflight passed after the KVM job.

The KVM used one transient DynamicUser unit at nice 19 with private networking, system and home protection, no privilege gain, a 64 MiB temporary mount and only loopback visible. Limits were half a CPU, 128 MiB, no swap, 16 tasks, 45 seconds runtime and five seconds to stop. On aroora the preflight and each client used systemd-run --user --scope -p Delegate=yes. The client checked delegated controllers and used equivalent CPU, memory and task limits with a 45-second timeout. File growth was disabled on both clients.

## Evidence and interpretation

Clients emitted four healthy synthetic readings, four reporting failures and four healthy readings. They used timestamps supplied by the Mac. Each waited for the matching up or down response. Timing in microseconds includes timestamp dispatch, receipt, projection and persistence. It excludes the return acknowledgement. The Mac projected aggregate frames into a fresh journal and confirmed each critical transition and resolution after reopening. No remote collector deployment or remote database failover was attempted.

The production decoder was still being developed at the time of the monitored window. The initial local rehearsal could not import it. The live harness used the existing bounded JSON decoder, verified channel labels and age, and retained the 36 synthetic frames locally. A separate offline replay applied the Phase 19 decoder using the original receipt timestamps, projected into another empty journal and checked the same transitions. The site evidence establishes transport and journal behavior. The final collector executable was tested separately on the Mac.

~~~text
aroora
Python 3.14.4
start local
start peer
start west
peer 12 accepted, median us 1839.5 max us 2372
west 12 accepted, median us 974.5 max us 2401
local 12 accepted, median us 1325.5 max us 4921
local reopened journal ['resolved', 'critical']
peer reopened journal ['resolved', 'critical']
west reopened journal ['resolved', 'critical']
start aroora
start local
local 12 accepted, median us 589.0 max us 1721
aroora 12 accepted, median us 6213.0 max us 7500
aroora reopened journal ['resolved', 'critical']
local reopened journal ['resolved', 'critical']
aroora1784741687
5.74 5.49 5.18 11/1299 1285195
MemAvailable:   41184412 kB
capacity-ok
start aroora
start kvm
start local
local 12 accepted, median us 888.5 max us 3711
aroora 12 accepted, median us 7895.0 max us 82582
kvm 12 accepted, median us 9547.5 max us 14202
aroora reopened journal ['resolved', 'critical']
kvm reopened journal ['resolved', 'critical']
local reopened journal ['resolved', 'critical']
aroora1784741687
5.74 5.49 5.18 2/1277 1285301
MemAvailable:   41190228 kB
capacity-ok
aroora 12 captured frames verified, journal newest first ['resolved', 'critical']
kvm 12 captured frames verified, journal newest first ['resolved', 'critical']
local 12 captured frames verified, journal newest first ['resolved', 'critical']
~~~
