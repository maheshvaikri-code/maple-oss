# MAPLE Web · three-host dispatch

24 December 2026 CST · Web platform 6cd2698 · [Site admission](../plans/pool-site.md) · [Local platform qualification](web-platform.md)

## Scope and build

A monitored synthetic dispatch used Mac Chrome as the client and a loopback Web gateway on the Mac. Aroora ran a disposable PostgreSQL 18.7 authority and comparison worker. One KVM unit ran a summary worker. Both Linux machines used Python 3.14.4. The Mac used Python 3.12. The standby role in the preflight names the third machine. There was no standby database, replication test or promotion in this exercise.

Built an offline Core wheel from the platform revision with a private development suffix in the temporary build tree. Both Linux hosts verified the same wheel and dependency bundle, unpacked only into disposable non-root environments and checked the local import path. The Mac used a clean local environment. The three-role verifier checked wheel identity, distinct hosts, fresh exercise reports and matching PostgreSQL tools. Separate database logins used SCRAM and TLS over loopback SSH forwards. No public database, application or model port was opened.

| Artifact | SHA-256 |
|---|---|
| maple_oss-2.3.0.dev0+g6cd2698-py3-none-any.whl | ddc9613b4d1a3f1e29a0f9e7480772527693e803eebffb48426b56afd937701e |
| Linux lab bundle | 88fa4a58aa936018a14e22b158780489f014b4fbe043c21a035982a27137d110 |

## Work history

- Both hostnames and pinned SSH identities matched. Both Linux clocks reported synchronization. The KVM first reported load 4.56 with 41934600 KiB available. Admission required load below 10, at least 4 GiB available and no competing MAPLE job.
- The operator authorized a monitored bounded job. At 22:17 the first unit rejected the scratch size. A local shell edit had failed and the probe measured /tmp while the mount was /tmp/maple. No database or worker started. The controller observed a broken pipe. Both units became inactive and were removed.
- After separate replacement approval, verified the probe and mount used the same path. At 22:18 KVM load was 8.43 with 41995232 KiB available. The replacement used a single low-priority dynamic user service with 50% CPU, 512 MiB memory, no swap, 48 tasks, 256 MiB temporary scratch, loopback-only networking and 220 seconds runtime plus eight seconds stop timeout. Aroora used a delegated user scope with 100% CPU, 768 MiB memory, no swap, 64 tasks and external timeout. Aroora remained powered on.
- Mac Chrome used the Web SDK to submit two distinct synthetic jobs, checked queued status and closed. The cloud worker ran the summary plan and the local Linux worker ran the comparison. A fresh Chrome process replayed the same job IDs. Both original receipts matched. The controller verified sum 8, minimum −3, maximum 7 and comparison winner index 0, plus the respective worker principals in Core history. Two completed runs and zero active agents were observed.
- Both temporary roots were removed. KVM memory peak was 105254912 bytes and aroora peak was 184446976 bytes. Neither unit reported an OOM kill. After exit, both trial units returned the load and activity states below. No production service was targeted. No claim of production performance or failover follows from this small run.

## Controller output excerpt

```text
preflight_passed 2.3.0.dev0+g6cd2698
Mac Chrome submitted two jobs, exited with both queued
{'summary': True}
{'clean': True, 'cpu_usec': 8670998, 'peak': 105254912, 'oom': 0, 'load': 8.4130859375}
{'comparison': True}
replayed original receipt, verified result and history cloud
replayed original receipt, verified result and history runner
{'completed': 2, 'active': 0}
{'stopped': True}
{'clean': True, 'cpu_usec': 1515093, 'peak': 184446976, 'oom': 0, 'load': 0.716796875}
trial complete 27.367
LoadState=not-found
ActiveState=inactive
```
