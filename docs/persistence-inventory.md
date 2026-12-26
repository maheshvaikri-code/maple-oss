# Persistence inventory at 6cac064

This is the baseline before Phase 5. Paths below are relative to `maple/` unless indicated. A successful open or `CREATE TABLE IF NOT EXISTS` alone does not establish schema compatibility.

## SQLite runtime stores

| Owner | Bootstrap at baseline | Boundary to preserve |
| --- | --- | --- |
| `state/store.py` | Database backend creates `state_entries` if absent | Version counter starts at zero per instance. Deleted keys leave no version history. Independent writers cannot rely on the instance lock. |
| `designer/studio.py` | Studio creates `versions` and `runs` if absent | 256 versions and 1,024 runs. Preserve run references to snapshots. |
| `observe/ledger.py` | Private ledger initializes `metadata` and `events`, user version 1 | One tenant, retention floor and initial capacity up to 100,000 events. |
| `operations/quota.py` | Publishes a completed `state` and `usage` database by hard link | Preserve policy, clock and usage together. Up to 16 scopes and 65,536 entries. |
| `connect/host.py` | SQLiteAudit initializes an unmarked empty file with `connect_events` and `tenant_events`, application ID 0x4D504C43, user version 1 | Dedicated file. At most one start and one terminal event per request ID. |
| `connect/control_store.py` and `connect/journal.py` | Separate explicit initializers create `maple_connect_controls` and optional `maple_connect_journal` on the same store. Both also support PostgreSQL. | Up to 1,024 controls per tenant and 1 MiB per document. Preserve journal request phases and prices alongside controls. |
| `communication/_resume.py` | Inbox creates `progress` and `chunks` if absent | One route and fixed window of up to 4,096 chunks. Restore cursor and tail with payloads. |
| `monitoring/distributed.py` | EvaluationLedger creates `producers` and `outcomes` if absent | Up to 1,024 producers and a window of up to 4,096. Keep sequence state with outcomes. |

## PostgreSQL durable authority

`durable/db.py` runs `Database.install()` under advisory transaction lock 182731109. It checks schema ownership, creates `maple_v1` and grants storage, then applies agent registry SQL, `schema.sql` (workflow definitions, runs, capacity, tasks and events), `stats.sql` and `guarded.sql` (plans, runs and events). It revokes public function access. The baseline has no ordered installation ledger.

Exchange (mail requests and limits) and coordination (version history) have separate owner installs after core. Succession rules require coordination. Preserve these optional objects, scoped grant rows, login roles and SQL privileges. Connect tables have their own initialization outside this installer.

## Other persistence boundaries

- `apps/maple-web/` owns separate SQLite stores in `ops_buffer.py` (route and pending deliveries, user version 1) and `ops_incidents.py` (owner and incidents). Browser IndexedDB v1 holds local data and scoped outboxes in `src/local.ts` and `src/outbox.ts` (100 jobs per outbox).
- File state, broker spools, lease records and durable task queues use local files. The autonomy modules also persist approvals, artifacts, events, handoffs, interactions, invocations, notifications, replay records, retrieval data, runs, sessions and checkpoints. Individual file replacement does not make a directory snapshot transactional. Preserve fencing tokens and pending work.
- Security audit and operations telemetry append logs. Retain these and durable archives separately. Memory state is volatile and the Redis StateStore backend is a stub.
- Connect source databases belong to the host. Sample inventories, Harness drill ledgers, examples and benchmark receipts are fixtures outside runtime migrations.

## Recovery boundary

Quiesce writers and capture a consistent backup before upgrade. Use SQLite backup or a clean offline snapshot including any required sidecars. Capture PostgreSQL roles and privileges with the database and preserve related file stores. Test restoration in isolation with the matching prior client. An aborted transaction only rolls back its own work. After a committed upgrade, preserve the current state and reconcile later writes, external effects and uncertain acknowledgements before switching back. Never infer non-delivery from a missing acknowledgement or reset version markers to force an open.
