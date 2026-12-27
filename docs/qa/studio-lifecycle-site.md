# Phase 22 • Controller recovery and capacity, 27 December 2026

## Physical exercise

The operator authorized a scoped aroora controller and one monitored, capped KVM worker. Used a local rehearsal, a scoped controller with a local worker, then one KVM job. The monitoring window is consumed. A new window is required for another KVM job.

Each remote process ran unprivileged through pinned SSH pipes with forwarding disabled. Before admission the clients checked cgroups for at most half a CPU, 128 MiB memory, zero swap and 16 tasks. Both had a 45-second bound and zero regular file growth. Aroora used systemd-run --user --scope -p Delegate=yes with nice 15. KVM used a transient dynamic user, nice 19, loopback-only network, strict filesystem protection and a dedicated 64 MiB temporary mount. No installed services, new listener, database promotion or production change.

The Mac gateway kept the disposable PostgreSQL authority, credentials, reservation validation and worker channel. The first controller exited deliberately after reserving one job under a three-second lease. The standby ran a bounded Python controller on aroora. It issued acquisition, claim, execution and settlement requests over the private pipe. It had a distinct owner and a ten-second successor lease. The Mac attempted a stale settlement after takeover and required refusal. The KVM ran fixed square computations for two six-job batches. Only the abandoned reservation could consume a second attempt. The harness required zero remaining queued, running and failed jobs and zero exit status from each client.

KVM capacity before and after, with hostname and process identifiers omitted. Each sample lists load averages and available memory. The checks found no overlapping lane unit.

~~~text
5.69 5.06 4.94
MemAvailable:   35824380 kB
capacity-ok
5.43 5.03 4.93
MemAvailable:   40920740 kB
capacity-ok
~~~

Scoped controller rehearsal followed by the monitored trial.

~~~text
admitted aroora
admitted local
original controller exited 42 epoch 1
successor acquired epoch 2 after 3.061 seconds
stale finish fenced
busy polls 25 completed 12 recovered 1 failed 0 running 0
aroora 0
local 0
admitted aroora
admitted kvm
original controller exited 42 epoch 1
successor acquired epoch 2 after 3.074 seconds
stale finish fenced
busy polls 25 completed 12 recovered 1 failed 0 running 0
aroora 0
kvm 0
~~~

This proves controller-process takeover with the Mac gateway still available. The remote clients did not run the complete resident CLI. It does not cover loss of the gateway, a database outage or whole-site disaster. The physical exercise used a development snapshot. The recorded preflight digest and final authority digest differ. No immutable execution snapshot is available for that run. Subsequent changes included contention bookkeeping and retry selection. No repeat remote job was started. The following local replay uses the final implementation with both clients on the Mac.

~~~text
admitted peer
admitted local
original controller exited 42 epoch 1
successor acquired epoch 2 after 3.06 seconds
stale finish fenced
busy polls 27 completed 12 recovered 1 failed 0 running 0
peer 0
local 0
~~~

## Resident SSH and capacity

Separately used a temporary pinned loopback SSH server. Verified 12 replies, observed failure after channel loss, then verified 13 replies on the automatically provisioned replacement. Drained and retired the temporary server.

~~~text
first batch {'starts': 1, 'restarts': 0, 'active': 1}
second batch {'starts': 2, 'restarts': 1, 'active': 1}
drained {'starts': 2, 'restarts': 1, 'active': 0}
~~~

Final local capacity sample on the Mac with disposable PostgreSQL. For each width, run one continuous controller with tenant quota equal to width and one slot per logical host. Submit four sequential 64-job batches of doubling tasks with values 0 through 63. Record elapsed time from submission through polling completion. Verify no failures, sampled reservations within quota and no active sessions after drain. Each host started once across all four batches.

~~~text
hosts 1 jobs 256 peak sampled 1 seconds [0.446, 0.665, 0.702, 0.671] jobs/s 103.03 {'starts': 1, 'restarts': 0, 'active': 0}
hosts 4 jobs 256 peak sampled 4 seconds [0.297, 0.5, 0.516, 0.541] jobs/s 138.03 {'starts': 4, 'restarts': 0, 'active': 0}
hosts 16 jobs 256 peak sampled 16 seconds [0.284, 0.488, 0.261, 0.502] jobs/s 166.66 {'starts': 16, 'restarts': 0, 'active': 0}
~~~

These are short local samples. They include startup and polling overhead. They cannot establish a sustained rate, a network service objective or capacity for model inference. The normal CLI lease is 20 seconds. The shortened drill timing is specific to this exercise.
