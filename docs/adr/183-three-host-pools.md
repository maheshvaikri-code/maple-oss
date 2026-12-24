# ADR 183 · Private trial connections

Use scoped temporary storage on aroora and the bounded dynamic KVM unit
from ADR 180. Keep PostgreSQL TLS on loopback with SCRAM logins for
each participant. Use paired SSH forwards through the Mac with strict
host keys and no agent forwarding. No public database listener. Treat
the Mac as a trusted controller. Avoid touching the existing host
databases, production workloads, network configuration or VM settings.
Use only synthetic inputs. No risk acceptance. Match pinned kits before
starting the disposable database. Hold the first handlers until the
observer checks both active leases. Reconcile after releasing work.
