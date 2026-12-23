# G5 security review of durable qualification

2026-12-23 · [Brief](../briefs/durable-runtime.md) · Changes since `1821ddb`, including the working tree and optional Temporal comparator.

**Security reviewer sign-off for the local pilot.** I found no blocking security regression within the brief's trusted organization, protected connectivity and authorized worker model. This review covers synthetic local qualification. Production deployments and untrusted worker isolation remain outside its scope.

## Trust boundaries

- **Receipts and ownership.** The client checks the exact six-text-argument function in `pg_catalog.pg_proc`. A session setting cannot supply the function's missing `proconfig` entry. The owner must control schema installation and stop writers during upgrades or rollback. The marker identifies a supported migration and assumes trusted DDL. The definer function pins its search path, checks the session user's workspace permission, scopes the key by principal and compares input before issuing its replay update. Bound values stay separate from SQL. Commit warnings return a stable error without the warning body.
- **Worker statistics.** The snapshot contains fixed numeric fields. It excludes payloads, task keys, identities and tokens. Timing collection preserves the pre-dispatch deadline and server-side generation checks. Metrics confer no permission to finish or retry a task.
- **Core NATS.** Reconnect and heartbeat drains share a single publisher. Capacity checks and separation policy run at admission. Existing queued objects are mutable references. Trusted callers must leave envelopes and nested payloads unchanged after sending. Use broker subject permissions for enforcement across hosts. Treat the undeliverable hook as privileged because it receives the message. Automatic retry can duplicate delivery.
- **Qualification tools.** PostgreSQL fault injection targets disposable private socket directories. The cancellation query filters the test sender, database, application, active commit and replication wait. The environment-driven load and failover modes still require a designated test database. The optional comparator and NATS drill use loopback services accessible to other local processes. Run only on a trusted host. Supply trusted binaries on PATH and a trusted absolute predecessor CLI. Argument arrays avoid shell evaluation. The comparator deliberately exits a child after committing its synthetic ledger. Retained directories contain synthetic data and consume disk space.

## Independent checks

A new PostgreSQL 17 cluster with TCP disabled ran the authority, worker, NATS broker, load harness and failover drill test modules. The broker tests used test doubles. pytest-asyncio warned about its unset default fixture loop scope.

```text
93 passed in 2.31s
```

On a second fresh cluster a non-owner submitter attempted to reset the replay marker and submit into another workspace. The owner checked the run count afterwards. Both test clusters stopped.

```text
metadata change FORBIDDEN
foreign workspace FORBIDDEN
runs 0
```

A local pattern scan checked private key headers, common service tokens, credential URLs and literal secret assignments in outgoing patches, the diff and untracked files. Counts are matches. This heuristic can miss custom credentials.

```text
history 0
diff 0
untracked 0
```

Strict offline `pip-audit --disable-pip --no-deps` used cached metadata for the durable CI lock and separately for the four extra Python pins in the [Temporal comparison](durable-temporal.md). Both runs warned about unhashed pins and ended with the same output.

```text
No known vulnerabilities found
```

The existing optional nats-py 2.17.0 package lacked cached metadata for my offline check. No project dependency or lock changed. These Python checks exclude native server binaries and embedded Go modules.
