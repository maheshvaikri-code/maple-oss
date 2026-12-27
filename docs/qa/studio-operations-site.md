# Operations outage qualification • 2026-12-26

One monitored KVM client ran under the approved Phase 17 window. The Mac hosted the monitor, disposable PostgreSQL databases and private synthetic Observe ledger. No local Linux host participated. The remote job exercised a client path over pinned SSH pipes. Only sequence numbers, readiness, timing and runtime availability crossed this channel. It exercised no remote database, remote Studio login, production workflow or failover.

The KVM capacity checks returned `capacity-ok` before and after. One-minute load was 5.73 before and 6.13 after. A transient dynamic user ran at nice 19 with half a CPU, 128 MiB RAM, no swap, 16 tasks, 64 MiB private scratch and a 45-second runtime cap. The client checked its cgroup, private scratch and loopback-only network. No deployment or production service changes were part of this trial.

## Procedure

1. Prepare a fresh, private Studio lab database and seed one synthetic observation. Start a monitor for the lab workspace with the reporting roles.
2. Request four samples. Require four registered agents whenever runtime is available.
3. In the disposable owner connection only, disable new connections to the workflow database for four more samples. Require runtime to be unavailable. Check all three policy nodes and the Observe event on every sample.
4. Reenable connections, wait six seconds for the first cooldown to elapse and collect four more samples. Verify the first restored reading shows recovery. Release the client and tear down the lab.

## Recorded output

The KVM trial used the initial monitor and telemetry implementation before the partial-window and draft fixes. The Mac-only repeat below used b5fb548. The six-second delay is deliberate and included in the client p95 and maximum. With 12 observations the nearest-rank p95 is the maximum. Server timing excludes the delay. These are functional checks with small samples.

~~~text
kvm 0 [('runtime', 'ok'), ('policy', 'ok'), ('observe', 'ok')]
kvm 4 [('runtime', 'unavailable'), ('policy', 'ok'), ('observe', 'ok')]
kvm 8 [('runtime', 'recovered'), ('policy', 'ok'), ('observe', 'ok')]
kvm roundtrip_us median p95 max (15551.0, 6018338, 6018338) server_us (3131.0, 5662, 5662)
12 samples per client. Four live, four unavailable and four live again. Policy and Observe stayed readable.
local 0 [('runtime', 'ok'), ('policy', 'ok'), ('observe', 'ok')]
local 4 [('runtime', 'unavailable'), ('policy', 'ok'), ('observe', 'ok')]
local 8 [('runtime', 'recovered'), ('policy', 'ok'), ('observe', 'ok')]
local roundtrip_us median p95 max (2754.0, 6017246, 6017246) server_us (2516.0, 6319, 6319)
12 samples per client. Four live, four unavailable and four live again. Policy and Observe stayed readable.
~~~
