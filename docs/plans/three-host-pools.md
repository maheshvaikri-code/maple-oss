# December 24 operator plan

Follow [the site plan](pool-site.md). H1 collects read-only facts, checks
caps, verifies the Linux archive and applies the installed preflight.
H2 uses one slot per Linux host. Hold two handlers on independent control
streams, then check the lease owners, original IDs, results and replay.
H3 uses a fresh process after both original slots withdraw. H4 records
unit counters, cleanup and remaining controls. Separate replication work
from dispatch. Restrict each KVM job to 240 seconds, 512 MiB, 48 tasks
and half a CPU. On aroora use 420 seconds, 768 MiB, 64 tasks and one
CPU, with private temporary storage on tmpfs within the memory budget.
No automatic promotion or changes to production hosts.
