# G4 persistence review at 965c590

**Return to build.** Code Reviewer, 2026-12-26. Reviewed `6cac064..965c590` against the [brief](../briefs/persistence.md) and [plan](../plans/persistence.md).

## Findings

1. **[BLOCKER] Open.** `maple/state/store.py:708–720` lets an open instance delete the only evidence that a clock has regressed. I reproduced this in a temporary database. Set key k, reset the clock using the fault from `test_clock_regression_rejected`, delete k with its original version, recreate it, then set with the stale original version. The final call succeeded. Check for a valid clock at least as high as the deleted row under the same write lock. Test that a missing or regressed clock leaves the row intact.

   ```text
   old 1 delete True
   replacement 1
   stale accepted True
   ```

2. **[MAJOR] Open.** `maple/durable/db.py:85–101` verifies column names and the existence of some primary key. Removing uniqueness on `runs(workspace, principal, submission_key)` or `tasks(run_id, stage, name)` changes neither result. Installation can therefore certify a database missing its deduplication constraints. Check key columns and required uniqueness against the catalog, with a transaction-scoped drift regression. This finding is from inspection. Live PostgreSQL verification belongs to the central run.

## Scope and evidence

I traced SQLite bootstrap and transaction boundaries, Connect companion initialization, legacy clock seeding, PostgreSQL migration ordering, SQLSTATE handling and the new CI evidence checks. The inventory covers restoration. The operator guide and changelog were still pending in this range. The SQLite catalog comparison excludes triggers, so its assurance assumes trusted files. The opt-in promotion drill and full suite are outside this targeted run.

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -q -o addopts= tests/state/test_database_integrity.py tests/test_sqlite_integrity.py tests/durable/test_installation.py::test_pinned_order tests/durable/test_identity_drill.py -m "not durable"
...............................................s                         [100%]
47 passed, 1 skipped in 0.22s
```

## G4 recheck at 03eed6f

**Pass.** Both findings closed in `6cac064..03eed6f`. No open blockers or majors. The following disposition supersedes the initial verdict.

1. **Clock regression resolved.** Both write paths check the clock against the highest persisted version under the writer lock. The version index and schema marker upgrade together. I repeated the original temporary SQLite probe with a regressed clock and checked the rejected delete, replacement and stale write.

   ```text
   delete DATABASE_DELETE_ERROR
   replacement accepted False
   stale accepted False
   value original
   ```

2. **Missing uniqueness resolved.** The installer requires the validated key definitions, including both uniqueness constraints. I checked the new transactional PostgreSQL regression and supplied a synthetic cursor to `_verify_catalog` with each unique constraint omitted separately. Each failed at the constraint check on the second statement. Live database execution remains with central verification. The catalog checks cover the declared keys, column names and required function names. They cannot establish equivalence of every type, check or function body.

   ```text
   runs SCHEMA_INCOMPLETE 2
   tasks SCHEMA_INCOMPLETE 2
   ```

Targeted rerun excluding the centrally managed promotion drill yielded the following output.

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -q -o addopts= tests/state/test_database_integrity.py tests/test_sqlite_integrity.py tests/durable/test_installation.py::test_pinned_order tests/durable/test_identity_drill.py -k 'not rotation_and_promotion'
...................................................                      [100%]
51 passed, 1 deselected in 0.20s
```

## G4 final delta at 4110d8b

**Pass.** Reviewed `03eed6f..4110d8b` and the formatting-only follow-up `506432a`. The migration now rejects triggers under the writer lock before changing either legacy schema. Both new regression cases compare the original database dump and schema version after rejection. Version 2 behavior stays unchanged. No new findings.

Targeted run at `506432a`:

```text
$ /tmp/maple-durable-1223/env/bin/python -m pytest -q -o addopts= tests/state/test_database_integrity.py tests/test_sqlite_integrity.py
............................................                             [100%]
44 passed in 0.23s
```
