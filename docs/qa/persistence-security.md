# G5 security review of persistence

**Local security sign-off for 6cac064..965c590** under the [brief](../briefs/persistence.md) and [ADR 223](../adr/223-persistence.md). No new blocking security finding under the documented private-file and trusted-owner assumptions. Live database qualification belongs to the central run. This review does not authorize release.

## Boundaries

- State versions, quota, audit history and durable grants must survive failed writes and stale clients. SQLite binds values, uses application-owned DDL and compares the catalog inside a transaction. State changes and clock updates share the writer lock and transaction. Database errors use generic messages. The caller controls the database path and must keep the directory private.
- SQLite checks application and version markers, tables, views and explicit indexes. It ignores triggers, including the fault injectors used by tests. Do not use this check to admit third-party files or databases with unreviewed triggers.
- PostgreSQL installation uses fixed package paths, pinned ordered SQL, bound ledger values, an advisory transaction lock, owner checks and PUBLIC revocations. The checksum covers package inputs. The catalog check covers column names and order, primary key presence, required function names and ownership. It cannot certify types, constraint definitions, function bodies, signatures or all ACLs. Review owner changes separately before upgrade. A prior client still needs its own compatibility checks.
- The drill accepts the expected SQLSTATE only on a driver database error or its specific broken-pipe cleanup chain. Other network failures remain failures. No new credential logging, command interpolation, unsafe deserialization or dependencies found in the changed lines.

## Local evidence

Ran tools/check_secrets.py --base with the full base SHA and scanned tracked and nonignored regular working files with its credential patterns. Ran pip check. Targeted pytest -q -o addopts= covered test_sqlite_integrity.py, state/test_database_integrity.py, durable/test_identity_drill.py and durable/test_installation.py::test_pinned_order. The existing opt-in rotation and promotion drill skipped. Pytest also warned about unset asyncio fixture loop scope.

```text
Secret scan clean across 6 commit(s).
working files 2209 matches 0
No broken requirements found.
47 passed, 1 skipped in 0.18s
```

Bandit -ll -q on the changed maple and tools files returned 1. Output excerpt follows.

```text
Total issues (by severity):
        Undefined: 0
        Low: 4
        Medium: 1
        High: 0
```

All flagged statements predate this range. B314 and B405 concern the local pytest XML reader in tools/check_test_evidence.py. It reads at most 16 MiB plus one byte and rejects oversized input, DTDs and NULs before decoding UTF-8. Only required test IDs and module names changed. B110 and B112 concern existing exception handlers in StateStore outside the SQLite changes.

No dependency declarations or locks changed. The [supply-chain baseline](supply-chain.md) records the cached Python advisory audit. No external lookup was made. Dependency consistency and cached results do not establish current vulnerability status. Require fresh hosted advisory checks before release.

## G5 recheck through 03eed6f

**Local security sign-off stands.** Reviewed the two implementation files and regression tests changed since 965c590. StateStore now checks the clock against the maximum surviving revision before every write, rejects unexpected change counts and upgrades the index transactionally. The new tests demonstrate rollback on extra trigger writes and an invalid v1 clock. Private file ownership remains essential because surviving rows alone cannot prove historical revisions of deleted keys.

PostgreSQL now verifies the required validated primary, unique and foreign key definitions under a transaction-local catalog search path. This supersedes the primary-key presence check described above. Other constraints, routine bodies and ACLs remain outside that comparison. Reviewed the missing task uniqueness test for the central live run.

Repeated the Git scan from 6cac064 and the same targeted pytest command. The same opt-in drill skipped and the asyncio warning recurred. Ran Bandit -ll -q on maple/durable/db.py and maple/state/store.py. No dependency changes.

```text
Secret scan clean across 8 commit(s).
51 passed, 1 skipped in 0.20s
Bandit exit 0
```

## G5 recheck of 03eed6f..4110d8b

**Local security sign-off stands**, including the formatting-only follow-up 506432a. StateStore now checks for legacy triggers under the write lock before changing v0 or v1 files. Both regression cases verify refusal, unchanged version and identical SQL dumps. This check applies specifically to StateStore migration. The private-file requirement still applies to current stores.

At 506432a, repeated the Git scan from 6cac064, ran pytest -q -o addopts= on tests/state/test_database_integrity.py and tests/test_sqlite_integrity.py, and ran Bandit -ll -q on maple/state/store.py. The asyncio warning recurred.

```text
Secret scan clean across 10 commit(s).
44 passed in 0.22s
Bandit exit 0
```
