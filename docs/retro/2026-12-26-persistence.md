# Phase 5 retrospective · 2026-12-26

G0–G7 covered local persistence controls. The [qualification](../qa/persistence.md) records failures and corrections. No production system was involved.

Independent SQLite clients exposed version reuse and an unprotected comparison. Moving allocation under the database writer lock solved the normal race. Review then showed that delete could erase evidence of clock regression. Keep the indexed maximum check before all writes and retain separate trigger mutation and migration tests.

The initial PostgreSQL catalog check verified column names and the presence of a primary key. A replacement table without task uniqueness could satisfy those conditions. Keep the rollback-only replacement fixture and explicit checks for required keys.

The CI rehearsal initially selected only report readers. Run the producing job and both checks together. Preserve the previous-client probe and verify actual stored receipts after application rollback. No change to doctrine proposed.
