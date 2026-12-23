# G4 review of durable qualification

Code Reviewer · 2026-12-23 · [Brief](../briefs/durable-runtime.md) · [Plan](../plans/durable-runtime.md)

Scope covers the changes since `1821ddb` through `f470aa7` and the working
tree including the failover, saturation and Temporal comparisons. This review
covers A1, A2, A5 and A6. It does not certify a 24-hour soak or host failover.

## Findings

| Severity | Location | Reproduction and required change | Resolution |
| --- | --- | --- | --- |
| Major | maple/durable/db.py, Database.call | The replay guard checks for a helper that survives replacement of submit_run by the prior installer. With the standby offline this lets replay return a receipt without confirmation. Bind the guard to the submitting routine and test a downgrade. | Rechecked after moving the marker to submit_run |
| Major | maple/broker/nats_broker.py, _publish_one | An admitted malformed header raises AttributeError during serialization. The queue retries forever. Classify this as a permanent error within serialization and verify the next valid send. | Rechecked in working tree |
| Minor | docs/qa/durable-saturation.md, opening summary | The highest receipt p95 was 8.176 ms across all trials. Limit the below-6 ms claim to overloaded trials. | Rechecked corrected summary |

## Independent evidence

The first focused run without a PostgreSQL endpoint reported two fixture skips.
I then used a new private PostgreSQL 17 Unix socket for the complete durable
suite. pytest-asyncio warned about an unset fixture loop scope.

```text
$ python -m pytest -o addopts= -p no:cacheprovider -q tests/durable tests/test_durable_workflow.py tests/broker/test_nats_broker.py
175 passed in 8.88s
$ python -m tools.durable_commit_loss_drill
private commit lab retained at /tmp/maple-commit-wqij_h8x
sender connection overrides error-only role messages
new submission: COMMIT_UNCONFIRMED, one local row
offline replay: COMMIT_UNCONFIRMED, history unchanged
online replay: original receipt and history on both servers
one eligible task, one verified result
both servers stopped
```

In another fresh replication pair I applied the SQL from
`git show 1821ddb:maple/durable/schema.sql` over the upgraded authority while
synchronous replication was healthy. After stopping the standby I called
the drill's `_cancel_commit` and repeated the submission with the current
client. The observed receipt came from the isolated primary.

```text
new submit unconfirmed
replay returned {'run_id': 'fc6d91f0-14e2-4af3-ae27-b0d6658fef45', 'version': '1', 'accepted_at': '2026-12-23T10:18:29.737073-06:00'}
```

I separately queued an offline PING with `priority=None` or
`timestamp="yesterday"` followed by a valid PING. Each case produced the
same queue length and counters before and after the correction, respectively.

```text
2 {'delivered': 0, 'undeliverable': 0, 'refused': 0, 'subscribedAgents': 0, 'connected': True}
0 {'delivered': 1, 'undeliverable': 1, 'refused': 0, 'subscribedAgents': 0, 'connected': True}
$ python -m pytest -o addopts= -p no:cacheprovider -q tests/broker/test_nats_broker.py
8 passed in 0.06s
```

Worker review covered serialized snapshots, failed polls, single counting
of heartbeat loss, ambiguous finish replies and expiry timing. I checked
the 20 reported saturation rows against their eight worker counts and
12-second schedules. The first output row gives trial count, total submissions,
highest receipt p95 overall and highest receipt p95 at 140/s or above.
Remaining rows show process count, sample count, nearest-rank p99 in ms
and reported seconds for the two original failover batches.

```text
20 24960 8.176 5.532
2 100 15441.939 15.441939
8 100 15227.535 15.227535
```

I inspected the Temporal provider ledger checks and failover stale-generation
probes. I did not rerun the long benchmark cohorts, Temporal comparator,
old-wheel upgrade or live NATS restart. The broker tests use a driver double.

## Final recheck

The revised guard reads the exact submit_run routine's configuration.
I applied the intermediate helper-based SQL from `f993867` and then the
old SQL from `1821ddb` to another new pair. The original cancellation
probe could no longer reach a replication wait because the client refused
the old routine before submission. I then installed current SQL, interrupted
a real submission, restored the standby, reapplied the old SQL and stopped
the standby again. Replay of the stored key was refused. The matching
schema still passed the commit interruption drill.

```text
sender did not wait for synchronous replication
legacy submission SCHEMA_UPGRADE_REQUIRED
new submit unconfirmed
legacy replay SCHEMA_UPGRADE_REQUIRED
$ python -m tools.durable_commit_loss_drill
private commit lab retained at /tmp/maple-commit-prp6xae1
sender connection overrides error-only role messages
new submission: COMMIT_UNCONFIRMED, one local row
offline replay: COMMIT_UNCONFIRMED, history unchanged
online replay: original receipt and history on both servers
one eligible task, one verified result
both servers stopped
$ python -m pytest -o addopts= -p no:cacheprovider -q tests/durable tests/test_durable_workflow.py tests/broker/test_nats_broker.py
178 passed in 8.93s
```

## Verdict

G4 passes for this slice. All three findings were resolved and rechecked.
Keep writers drained while changing the schema as the upgrade guide requires.
