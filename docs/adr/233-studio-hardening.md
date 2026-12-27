# 233 • Serialized shared directory

Accepted for a bounded lab. Store one SQLite image per tenant under a PostgreSQL row lock. Each operation uses a new transaction, verifies the image authentication tag before loading into memory and persists writes before returning. This preserves all existing invariants without maintaining two SQL dialects. Cost scales with database size, so enforce a hard cap. Never use shared filesystem locking. PostgreSQL is trusted for freshness. Keep independent checkpoints for recovery.

CISO G1 co-sign for isolated synthetic use. Trust the process hosts and profile custodians. Bind approvals to authenticated local administrator identities, deny self approval and never log credentials. Protect stored state with a separate private key. A compromised service host or credential issuer is outside this model.

Head of Data G1 co-sign for synthetic records only. Aliases, memberships, sessions and actor references stay within trusted hosts and the dedicated database. Purging live fields cannot remove WAL, snapshots, backups or immutable evidence. Restrict copies separately. No real records pending retention approval.
