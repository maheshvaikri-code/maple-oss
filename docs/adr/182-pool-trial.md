# ADR 182 · Separate process continuity from physical failover

Use isolated local PostgreSQL 17 peers for physical replay and a temporary
KVM PostgreSQL 18 primary for cross-host pool dispatch. Reject a combined
remote failover while aroora is offline. A single-machine stop provides
only lab isolation. No authority to promote on a shared host.

Keep ADR 180 controls. CISO scope is the verified private tunnel and
disposable user with one worker slot. Data scope is synthetic receipts
and timings. No live applications, external effects or risk acceptance.
