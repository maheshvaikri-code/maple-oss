# Verify enterprise operations

Use these checks before scheduling a supervised pilot. Start with the [phase matrix](enterprise-30-45.md), [gateway trial](qa/enterprise-gateway-site.md) and [architecture decision](adr/249-enterprise-operations.md). These commands work from a source checkout. They never accept a production endpoint, identity or backup path.

## Access lifecycle · 31

~~~sh
python -m tools._enterprise_access
~~~

Run on a POSIX host. Two clients share a disposable Studio SQLite directory with two organizations. The test revokes one session, races two permission reductions against the same revision and checks that existing permissions stop working. It verifies suspension, denied access, the unaffected peer and audit history. A nonzero status means the operator should investigate before accepting the build. The synthetic users do not establish customer identity provider compatibility.

## Installed Core · 33 and 42

The [hosted installation job](../.github/workflows/durable.yml) starts from the current source wheel. The build uses the existing dependency constraints and a local wheelhouse. The pinned Python base and kind node images are CI inputs. Neither image is published by this workflow.

~~~mermaid
flowchart LR
  W[Build Core wheel] --> D[Offline image build]
  D --> A[Network-disabled Docker check]
  D --> B[Local kind cluster]
  B --> J[Restricted Kubernetes Job]
  A --> C[Compare doctor reports and completed steps]
  J --> C
~~~

The [installer](../tests/installation/qualify.sh) requires a disposable hosted Linux runner. It creates its own kubeconfig, imports the local image and runs a fixed graph with two steps. The [Job](../tests/installation/job.json) requires non-root execution, a read-only root filesystem, no elevated capabilities, no service account token, bounded resources and no workload image pull. It has a 90-second deadline and no retries. The test compares both reports byte for byte. Only the Docker run disables networking. The Kubernetes workload performs no intentional network operations. This check cannot establish a network policy or qualify a long-running deployment, upgrades, image signing or cloud IAM.

## PostgreSQL recovery · 35

~~~sh
python -m tools._enterprise_restore
~~~

Requires POSIX, Python 3.11 or newer with MAPLE's durable extra, and PostgreSQL 17 binaries on PATH. Use a trusted local host with private temporary storage. The tool creates an isolated cluster in /tmp, disables TCP listeners, installs the schema, inserts synthetic workspace limits and stops the source. It rejects links and oversized backups and compares file digests before and after copying. It adds an unexpected file to prove refusal. A fresh server starts against the verified copy and checks every expected row. A write then proves the restored server accepts changes. The source remains offline and unchanged. Both copies are temporary.

Recovery timing starts before copying the verified backup and ends after the new write is independently read. It excludes backup creation, original server shutdown, off-site transfer, application cutover and cleanup. This is a same-host cold restore of synthetic capacity settings. No Studio review decisions or workflow grants enter the backup. For gateway failover with actual remote workers see the [separate trial](qa/enterprise-gateway-site.md).

## Concurrent workflows · 43–45

Use the [Phase 43 benchmark guide](workflow-benchmarks.md) for repeated measurements across thread counts and paired worker recovery. The single-width check below compares against a separately retained baseline.

~~~sh
python -m tools._enterprise_load --workers 8 --runs 10000 > baseline.json
python -m tools._enterprise_load --workers 8 --runs 10000 --compare < baseline.json
~~~

Capture the baseline in a fresh, private directory outside the repository or redirect to a new file there. Use a trusted, separately retained baseline on the same machine, with comparable background load and identical settings. The report names the workload, operating system, Python implementation and minor version. It cannot verify machine identity. The drill processes two synthetic invoice populations, checks each run ID, state, node order and tenant-specific total and measures nearest-rank p50, p95 and p99 latency. Throughput includes concurrent submission and completion after worker setup. Workers each own an in-memory workflow. Results exclude database persistence, model inference and distributed transport.

A comparison returns 2 for a throughput drop over 20% or a p95 or p99 increase over 20%. Invalid evidence or a failed workload returns 1. Do not replace a baseline to conceal a regression. Preserve machine and configuration details and investigate timing variance before changing a threshold. CI runs the functional workload without a cross-machine timing threshold.

## Withdrawal

Stop the disposable checks and retain aggregate reports. CI removes its named cluster on exit. The hosted runner is disposable if the job is interrupted. Revert the operational checks and workflow steps through review. No production migration or rollback is involved. The full-rate soak and independent enterprise assessment remain outstanding.
