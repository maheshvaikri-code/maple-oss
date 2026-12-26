# Phase 5 plan

1. Freeze this contract. Separate workers handle StateStore tests, a local-only driver diagnostic correction and a read-only inventory. Implementation of database migrations stays serial.
2. State tests own tests/state/test_database_integrity.py. Verify fresh, legacy, reopen, stale delete and set, concurrent independent writers, deletion/recreation and rollback. Use the public store methods, existing error types and disposable SQLite files. No assumptions about internal clock names. Positive expected_version on missing key must fail, zero creates.
3. Drill worker owns tools/durable_identity_drill.py and tests/durable/test_identity_drill.py. Narrowly recognize the documented pg8000 InterfaceError caused by BrokenPipeError while closing after an exact DatabaseError SQLSTATE. Keep wrong states and plain network failures fatal. No database changes.
4. Inventory worker owns docs/persistence-inventory.md. Map MAPLE-managed persistence, bootstrap, limits and rollback from base. No code changes.
5. Integration owns serial database changes and additional SQLite and PostgreSQL tests, CI, operator guide, changelog and qualification. Validate store shapes before writes. Exercise old clients in private labs. Preserve existing transport error contracts.
