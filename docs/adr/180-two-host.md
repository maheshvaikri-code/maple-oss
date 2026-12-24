# ADR-180 · Isolated two-host exercise

Use the verified SSH endpoint and strict host keys. The Linux side runs
one transient service at a time with a dynamic user, private temporary
storage, half a CPU, 512 MiB memory, finite lifetime and loopback-only
traffic. No production credentials or data. Pass only the minimum
reviewed runtime and pinned wheels. Use a private PostgreSQL 18 cluster
and ephemeral SCRAM roles. TLS verifies the server through an SSH forward.
Stop the test instance before exit. Measure resource use from the unit.
CISO boundaries exclude any change to existing authentication, network
or service configuration. Head of Data limits storage to synthetic events
and metadata. No risk exception. An isolated restart tests process loss,
not power loss, replication or host fencing.
