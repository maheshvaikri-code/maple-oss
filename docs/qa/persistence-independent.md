# G5 independent persistence QA

**QA verdict — fail, return to G3.** Reviewed 6cac064..965c590 against docs/briefs/persistence.md. Both findings below reproduced on disposable SQLite files under Python 3.12.

## Blocking findings

1. **AC1, high — stale write accepted after clock regression.** Open a database StateStore and set k to 1. Commit `UPDATE maple_state_clock SET revision=0` on another connection, as in the clock regression test. On the still-open store, delete k with expected version 1, set k to 2, then set k to 3 with the stale expected version 1. The delete should fail before erasing the evidence of clock regression. Observed output from printing the deletion result, versions and final result's is_ok flag follows.

    ```text
    delete True
    old, new 1 1
    stale write accepted True
    ```

2. **AC2, high — bootstrap accepts a trigger that changes writes.** Initialize a fresh StateStore and commit the following schema change from another connection. Reopen the store, set k to 42 and read it back. Bootstrap should reject the incompatible schema. The write reported success with a different value from the one stored.

    ```sql
    CREATE TRIGGER drift AFTER INSERT ON state_entries
    BEGIN UPDATE state_entries SET value='0' WHERE key=NEW.key; END
    ```

    ```text
    reported 42 stored 0
    ```

Both findings require regression tests and verification on the corrected candidate.

## Targeted regression evidence

```text
/tmp/maple-durable-1223/env/bin/python -m pytest -q -o addopts= tests/state/test_database_integrity.py tests/test_sqlite_integrity.py tests/durable/test_identity_drill.py tests/durable/test_installation.py tests/test_engineering_evidence.py
..............................................s.ssssss.................. [ 82%]
...............                                                          [100%]
80 passed, 7 skipped in 2.91s
```

AC1 checks included concurrent writers, stale versions, legacy rows, rollback and exhaustion. AC2 checks covered reopens, foreign IDs, partial schemas, future versions and Connect companions. AC3 local checks included migration order and driver diagnostics. The full suite, live PostgreSQL verification, prior-client compatibility, security sign-off and AC4 recovery qualification belong to the central run. The baseline inventory includes recovery guidance. No release or production actions performed.

## Reverification at 03eed6f

**QA verdict — fail, return AC2 to G3.** AC1 closed. The original clock reproducer now rejects all three operations and retains the initial value. Trigger-induced silent data changes also rolled back. Bootstrap still accepts a persisted trigger and migrates an incompatible legacy file before it detects the problem at first write.

To reproduce, create a fresh SQLite file using `StateStore._ENTRIES` alone, then commit the same drift trigger above. Compare `PRAGMA user_version` immediately before and after constructing StateStore, then attempt the original write. The legacy file advanced from 0 to 2. AC2 requires refusal before mutation. Add a regression checking the legacy schema and marker remain unchanged.

```text
delete rejected True write rejected True stale write rejected True stored 1
new opened 2 -> 2 write rejected True stored None
legacy opened 0 -> 2 write rejected True stored None
```

Same targeted command as above, including new clock, trigger and index upgrade tests.

```text
..................................................s.sssssss............. [ 78%]
....................                                                     [100%]
84 passed, 8 skipped in 2.59s
```

## Reverification of 4110d8b at 506432a

**G5 targeted QA verdict — pass.** Both independent findings are closed. The checkout included a formatting-only follow-up to 4110d8b. For each legacy version I seeded a row and the original drift trigger, then compared the entire file before and after constructing StateStore. Both files remained byte-identical.

```text
0 unexpected trigger during state migration byte identical True
1 unexpected trigger during state migration byte identical True
```

The same targeted command covered both new legacy refusal cases, the live clock regression, current-version trigger rollback and the original failure injection. Version 2 can open with a trigger. Unexpected additional row changes abort the write. Central verification still owns the full suite and live database evidence.

```text
....................................................s.sssssss........... [ 76%]
......................                                                   [100%]
86 passed, 8 skipped in 2.66s
```
