# Recovery verification
1. Disk-backed abrupt stop and same-directory restart. Verify acknowledged
   work survives and uncommitted work disappears.
2. Break a live transport during an in-flight transaction. Verify unknown
   outcomes by identity, including duplicate suppression and rollback.
3. Automatically fence only a disposable local primary, gate promotion
   on positive shutdown and replay, restore a fresh synchronous peer and
   verify new work there. Reject missing or inconsistent evidence.
4. Review changes independently, run regression, document the separate
   infrastructure requirements and qualify the timed profile when authorized.
