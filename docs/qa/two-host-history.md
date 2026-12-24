# Two-host work log · 2026-12-23 CST

The [results](two-host.md) and [criteria](enterprise-coverage.md) distinguish
this trial from past runs. The [brief](../briefs/two-host.md) covers a
single disposable database on the KVM. Local Linux remained out of scope.

| Local time or stage | Action and evidence |
| --- | --- |
| 21:15 | Baseline 7ab8407 recorded the earlier local kit. |
| 21:43 | Verified designated KVM identity and available capacity. Initial 1-minute load was 5.84 on 12 cores. Selected one low-priority job at a time. |
| 21:44 | 7e61f73 recorded isolation, test scope, plan and ADR 180. Two mount probes reported larger parent filesystems. Withheld database startup until the dedicated 256 MiB memory filesystem was verified. |
| 21:45 | cc90ccb added matching PostgreSQL 18 toolchain checks. 28cd905 added the exchange commands and tests. Froze the source with git archive. Stamped the build copy only. |
| 21:45–21:51 | Full Mac regression, packaging and focused suites. Independent code, security, QA and coverage reviews used local evidence only. |
| 21:47–21:50 | linux1 hit the 155-second subprocess timeout. No completed test report. Enabled progress output and split cases. Allowed bytecode caching inside the disposable filesystem. |
| Pair | Wrong password, admission, pending state, immediate database stop, offline refusal, recovery, completion, replay, grant reconciliation and revocation. No persistent worker was installed. |
| 21:52–21:53 | linux2 completed with one missing Python driver failure. Root cause was the Linux test bundle omitting nats-py. The failing handshake test directly imports the driver even without a server. Its expectation was retained. |
| Mac drills | The first upgrade invocation refused the omitted predecessor argument before setup. Supplied the isolated pilot 3997834 CLI. The populated upgrade and rollback checks completed. |
| 21:53–21:57 | linux3 narrowed the transferred support files after security review. Hit 165 seconds during the multi-process exchange test. No final XML. Split the entire selection again. |
| 22:00 onward | Audited and added pinned nats-py 2.17.0 and protobuf 7.37.1 to the temporary test bundle. Separated CLI-heavy files. Used a fresh database for each invocation. |
| 22:04–22:05 | linux6 stopped at collection. The reduced payload omitted tools.durable_partition_drill, required indirectly by durable_soak through durable_failover. No case completed. |
| 22:09 | linux7 included the missing helper from the frozen revision and retained the full linux6 selection. |
| 22:12 | linux7 hit the 165-second cap during statistics. Separated the workflow CLI commands from the remaining six files for complete case-level evidence. |

The cap remained 50% of one CPU, 512 MiB RAM, no swap, 48 tasks,
256 MiB scratch and 240 seconds per unit. Each controller verified host
identity, load below 10 and at least 4 GiB available memory before startup.
The transient service used a dynamic account, restricted filesystem, low
CPU and IO weights and loopback-only IP access. No changes were requested
to production services, databases, firewall rules, packages or containers.
No production telemetry was gathered to quantify contention.

The original trials transferred extra project test sources. The
[security review](two-host-security.md) records the subsequent narrowing.
The Mac retained private disposable drill data for diagnosis outside the
repository. The kit excludes credentials, raw parameter values, server
logs, launchers and connection settings.

At 22:15 linux8 finished and linux9 began. At 22:18 linux9 completed.
The operator verified removal of the transient unit and closure of the
trial SSH connection. Final results cover 406 distinct selected Linux
cases after reconciliation. Three timeouts, one collection error and one
missing-driver failure remain in the attempt history.
