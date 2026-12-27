# Phase 16 • Remote client trial

26 December 2026. The operator confirmed monitoring for one capped synthetic KVM job and scoped aroora jobs. The Mac owned a private PostgreSQL 17 directory, synthetic organization, SCIM user, two-actor approved role and short-lived operator session. An isolated client sent only sequential numbers over a pinned SSH pipe and verified the returned decisions. A separate native reader executed one touched session check per request. After response 24 the authority committed one revocation. Subsequent reads had to fail with the precise session-unavailable error. The authority also checked the absence of live sessions and the final audit event.

The local rehearsal completed before the KVM job. The KVM control verified the pinned host, load below 10, at least 4 GiB available and no competing MAPLE unit. The single collected DynamicUser unit had isolated networking, protected system and home, nice 19, no privilege gain, a private 64 MiB scratch mount, half a CPU, 128 MiB RAM, no swap, 16 tasks and 45 seconds plus five seconds to stop. The client checked effective limits and allowed no file writes. The Mac sent no database credentials or user records. Afterward no MAPLE unit remained. The operator was notified that monitoring could end.

Output includes the preflight, measured microseconds and postflight. The 95th percentile is observation 46 of 48 ordered by duration.

~~~text
aroora1784741687
4.74 5.69 5.63 3/1272 3957056
MemAvailable:   41312844 kB
capacity-ok
kvm roundtrip_us median p95 max (9937.5, 24475, 41652) server_us (2325.0, 3829, 7454)
Each client verified 24 grants and 24 denials after one committed session revocation.
aroora1784741687
5.00 5.73 5.64 3/1273 3957230
MemAvailable:   41312236 kB
capacity-ok
~~~

This verifies a remote client and Mac-hosted authority, leaving actual database promotion to an isolated local PostgreSQL pair. No production replication or host-fencing claim. The first two aroora attempts timed out before any scoped command could run. Both addresses had the same pinned host identity.

A later scoped connection to the supplied aroora address also timed out. No aroora workload was executed.
