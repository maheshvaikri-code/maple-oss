# 236 • Local fleet journal

Use a separate private SQLite file shared by operator processes on one host. Process memory loses evidence on restart. A central database service would need new credentials and network authority. Each process reports its own server-configured cluster and reads only the explicitly configured roster within one tenant and workspace. Cluster names are operator assertions. Use a separate journal per roster and directory. No cross-host coordination claim.

CISO G1 approval for synthetic use with managed sessions, directory membership rechecks, server-selected cluster, independent expiring decisions and no suppressing critical transitions. A local JSON outbox allows integration without arbitrary destinations or background delivery.
Head of Data G1 approval for bounded versioned storage of aggregate observations, alert transitions and opaque decision identifiers. No traces, credentials, endpoints or personal information. One-minute samples measure observed availability. Missing minutes and partial usage must remain explicit. No billing or contractual uptime determination.
