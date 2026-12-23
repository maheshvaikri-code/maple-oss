# Connection loss during an external update

2026-12-23 · [ADR-172](../adr/172-durable-execution-authority.md) · [Executable drill](../../tools/durable_partition_drill.py)

## Reproduction

Run from the checkout as an unprivileged account with the durable extra
and PostgreSQL 17 initdb, pg_ctl and postgres on PATH.

```sh
python -m tools.durable_partition_drill
```

The drill creates a private directory under /tmp and starts a disposable
database listening on two private Unix sockets. It leaves the stopped
cluster, server log and synthetic SQLite service ledger in the printed
directory. No existing cluster or application credentials are needed.

## Fault and checks

1. A submitter queues one keyed ticket action. Worker one acquires a
   three-second lease, commits the external update and holds its handler open.
2. The harness confirms the first login can renew its current generation.
   It temporarily replaces only that worker's socket path with a bound
   socket without a listener. The real renewal thread must observe a
   connection refusal. The database remains reachable at the second path.
3. A second login must fail to claim immediately. It polls every 50 ms
   until the lease expires. The harness never edits timestamps.
4. Inside the replacement handler, restore connectivity and issue both a
   renewal and a conflicting completion as worker one, using its original
   generation and incarnation. Require STALE_LEASE for both before the
   replacement repeats the provider request.
5. Release the first handler after recovery. Require its renewal error,
   exactly two ownership generations and the same task ID in both provider
   calls. Verify the external ledger and the recorded result separately.

## Evidence

Darwin arm64, Python 3.12.16, pg8000 1.31.8 and PostgreSQL 17.12.
Black, isort, Flake8 at 88 columns and strict mypy with silent imports
passed. The command exited 0.

```text
private drill retained at /tmp/maple-partition-yqbzxfl_
reconnected renew_task refused: STALE_LEASE
reconnected finish_task refused: STALE_LEASE
takeover through completion: 3.078s
first worker renewal failed: DATABASE_UNAVAILABLE
lease history: [('one', 1), ('two', 2)]
2 keyed calls, 1 provider update, 1 recovered result
server stopped
```

This is a single timing sample from just before endpoint isolation until
the second worker returned. Both worker instances ran in the same Python
process. Physical host isolation, silent packet loss, long-lived TCP
connections and database failover require separate evidence. The synthetic
provider deduplicated the two requests. Database fencing alone cannot
prevent duplicate external effects.
