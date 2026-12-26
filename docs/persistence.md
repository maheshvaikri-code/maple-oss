# Phase 5 · Database integrity and upgrade guide

See the [baseline inventory](persistence-inventory.md), [architecture decision](adr/223-persistence.md) and [qualification record](qa/persistence.md). These checks cover Core SQLite stores and the durable PostgreSQL installer. Optional PostgreSQL extensions, Web operations databases, browser storage and file backends have separate lifecycles.

## SQLite StateStore

Use a dedicated file in a trusted private directory on one machine. Stop older writers before the first open. Opening StorageBackend.DATABASE automatically upgrades the file inside BEGIN IMMEDIATE. Allow disk space for the index and transaction journal. A version 0 file may be empty or contain the compatible state_entries table. The first migration initializes the clock from the largest surviving version. Version 1 already has a clock. The second migration adds the state_revision index for the maximum-version lookup. Version 2 is current. Legacy triggers stop the upgrade. An interruption rolls back the DDL, clock and format marker together.

| Operation | SQLite behavior |
|---|---|
| Set without expected_version | Create or replace using a new committed revision |
| Set with zero | Create only when absent |
| Set with a positive version | Require that exact existing version. Missing or stale keys return VERSION_MISMATCH |
| Conditional delete | Match the existing version. An absent key returns false. Keep the clock after deletion |

Each write reserves the SQLite writer before checking the clock and current row. The new version and value commit together. Failed writes do not notify listeners. Notifications are local and can be lost on process failure. Old deleted versions cannot be reconstructed from legacy rows. Discard outstanding pre-upgrade version tokens. The clock depends on trusted storage and cannot detect an entire file restored to an earlier point.

```mermaid
sequenceDiagram
  participant A as Writer A
  participant DB as SQLite
  participant B as Writer B
  A->>DB: Reserve writer and compare revision 5
  B->>DB: Request writer with expected revision 5
  DB-->>A: Commit clock and value at 6
  DB-->>B: Compare after lock acquisition and reject stale revision
```

## Other Core SQLite stores

Designer, Observe, quota, Connect audit, Connect controls and operations journal, resumable inbox and distributed evaluation validate their owned table and index definitions at initialization. Their format markers are unchanged. Connect controls and journal may share one dedicated database. Keep these files separate from unrelated application tables and custom indexes. DDL changes can cause rejection even if an operator considers them equivalent. These checks do not authenticate files, validate all user data or forbid every trigger in every store.

## Durable PostgreSQL

Run Database.install() as the dedicated schema owner with a verified backup. A transaction-scoped advisory lock serializes installers. The first run on a fresh or pre-ledger database applies the existing ordered SQL bundle and records revision 1 in maple_v1.schema_migrations. Subsequent runs check the ordered history and SHA-256 digest before skipping applied revisions. Append corrections as new revisions. Keep earlier inputs immutable.

The installer checks owner, permanent table names, ordered columns, primary keys, deduplication constraints, foreign keys and required routine names. It does not verify every type, check expression, function body, grant or external extension. A trusted administrator and protected schema remain necessary. Checks run during installation.

| Failure | Operator action |
|---|---|
| UNTRUSTED_SCHEMA | Check the login and object ownership |
| SCHEMA_VERSION_MISMATCH or MIGRATION_CHECKSUM_MISMATCH | Stop and compare release, migration inputs and recorded history |
| SCHEMA_INCOMPLETE | Inspect missing or changed objects against a known-good backup |
| Lost commit response, DATABASE_ERROR or COMMIT_UNCONFIRMED | Establish the current writer and inspect migration history or recover the original receipt with the same submission key before retrying |

## Rehearsal and rollback

1. Pause writes, inventory active leases and outstanding work, capture consistent SQLite backups and a PostgreSQL backup including roles, grants and required recovery logs. Verify restoration in isolation.
2. Rehearse on disposable copies with old and new clients. Verify data, receipts and permission denials. Run SQLite integrity_check and foreign_key_check. Reopen twice and confirm the migration marker and application data remain stable.
3. Roll out one owner installation at a time. Keep stale clients fenced. Verify the candidate before restoring write traffic. For a local PostgreSQL 17 rehearsal with the pinned prior client, run `bash tests/durable/qualify_upgrade.sh` in a full Git checkout using private temporary storage and an unprivileged account.
4. On failure, stop writes and preserve the failed copy. Never clear the version, remove the ledger or edit recorded checksums to force startup. Previous SQLite clients can read the qualified state entries but their writes bypass the new clock. For a writer rollback, restore the matching backup and reconcile newer writes and external effects before resuming. The PostgreSQL rehearsal covers the tested additive upgrade and earlier client without downgrading the database.
