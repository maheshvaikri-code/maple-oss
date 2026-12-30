# Workspace worker scale lab

Run a disposable, offline [Workspace runtime](workspace-runtime.md) on one machine. Use a private terminal, an unprivileged macOS or Linux account, Python 3.11+ with the checkout's durable and security extras, and PostgreSQL 17 with `initdb`, `pg_ctl` and `postgres` on PATH. Use only synthetic data. Keep the launch output private because it contains temporary access keys.

From the repository root, start two copies of each stage.

```sh
python -m tests.workspace_scale_lab --replicas 2
```

Choose 1 (the default), 2 or 3 replicas per stage, for three to nine worker processes. Each process runs one of router, researcher and evaluator for both tenants. Two gateways share one temporary database on a private Unix socket. The launcher checks each worker's stage, counts live offline registrations for each tenant and probes both tenants on both gateways before printing the two launch records. Open one gateway with its own red Alice key and ask a returns question. Look for the saved draft on the other gateway using its red Alice key. Blue should still be empty.

**Stop and roll back.** Press Enter in the launcher or close its standard input. The launcher closes worker and gateway inputs, waits for child processes and disposes of its temporary cluster. Startup failures also unwind the processes already started. For a missing registration, failed readiness check or incorrect saved outcome, stop the lab and run `python -m tests.workspace_runtime_lab` for the original single-worker-per-stage profile with a fresh database. Never reuse old keys or point another profile at these tables.

## Repeat the comparison

```sh
python -m tests.workspace_scale_trial
python -m pytest -o addopts= -q tests/test_workspace_scale.py tests/test_enterprise_installation.py tests/test_connect_installation.py
```

Each comparison starts a fresh lab with one worker per stage, then another with two. Each runs ten rounds of two concurrent requests, one per tenant, alternating which gateway serves each tenant. Both tenants use the same thread and run identifiers with different questions. The trial checks the exact expected draft, citation, revision and three passing stages. It reads the other gateway, replays the original request there and checks the Studio event count. Mismatches or request errors count as failures and cause a nonzero exit. Counts are cumulative, so a missing saved row can also invalidate later rounds. A startup error aborts the comparison.

Latency covers the first HTTP work request through decoding the response, excluding startup, readback and replay. Percentiles use nearest ranks among verified samples. A run with no verified samples prints null percentiles. See [recorded results and limits](qa/workspace-scale.md).

## Installation boundary

The scale launcher requires the source checkout. The provider-neutral [installation exercise](../tests/installation/qualify.sh) checks the installed Core package and separate Connect probes. Its restricted Kubernetes Job runs the local Core image. It has no Workspace command, environment, volume mount or exposed container port. The focused tests check those inputs and the hosted-runner guard locally. They require no cloud account, container build, Kubernetes context or deployment. They do not qualify a hosted Workspace installation.
