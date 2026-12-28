# Hosted worker recovery · 28 December 2026

The owner authorized the local lane plus one monitored KVM job and scoped aroora checks. Reused the prior pinned SSH lane launcher with gateway-only mode. The unchanged gateway, worker and PostgreSQL fixtures came from 11c3622b. This trial covers the gateway path. It does not qualify remote database recovery, a Kubernetes deployment or the new cold-copy tool.

## Admission and control

The Mac owned the private disposable PostgreSQL pair and both gateway processes. Two resident workers accepted only synthetic square jobs over SSH pipes. Each Linux job had a 45-second deadline, half a CPU, 128 MiB of memory, no swap and 16 tasks. The dynamic KVM unit had private networking, 64 MiB scratch and nice 19. The aroora worker ran under a delegated user scope. Workers checked cgroup limits before accepting work. The owner retained stop authority. The KVM checks found no other MAPLE units and measured one-minute load 4.42 before and 4.66 after. Both checks returned capacity-ok.

## Evidence

The local rehearsal returned the following result.

~~~text
{'mode': 'gateway', 'promoted': False, 'epoch': 2, 'done': 12, 'retried': 1, 'events': 3, 'drain_seconds': 5.391}
~~~

The monitored exercise returned the following output.

~~~text
worker sha256 6888360a59cb3a6def0a6a034f0c4850243bd3150652ef18ceaf2ecc1a809f2a
admitted aroora 39a1ca1209d797cc9107c3e3ebf5f689923a18803ad16476dd917df2927f69b0
admitted kvm 39a1ca1209d797cc9107c3e3ebf5f689923a18803ad16476dd917df2927f69b0
worker exits [0, 0]
{'mode': 'gateway', 'promoted': False, 'epoch': 2, 'done': 12, 'retried': 1, 'events': 3, 'drain_seconds': 5.509}
~~~

The first gateway stopped with one unacknowledged result. Its replacement took the next epoch, retried that item and drained the queue. The old settlement was refused. Timing covers the drain after gateway loss. No database promotion, installed service, public listener or production operation. A new monitored window is required before any additional KVM job.
