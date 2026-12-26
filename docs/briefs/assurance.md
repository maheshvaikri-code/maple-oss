# Phase 8 · Disaster recovery and high availability

Base 956fe5c. A local operator needs one reproducible decision about recovery readiness. Exercise real PostgreSQL 17 with synthetic work inside private disposable directories only. No customer data, outside endpoints, production fencing, production SLA, new dependencies or public API changes.

1. Verify backup contents before starting a restored server. Compare a separately pinned MAPLE workspace inventory and external receipts before any dispatch. Reject a changed backup and a missing receipt. Recover both queued and completed work.
2. Rehearse synchronous failover through fence, WAL and receipt validation, promotion, reseed and verified application completion. Refuse stale and repeated authorizations. Prove exact receipt and result parity across both nodes.
3. Exercise real worker isolation, unavailable dependencies and missing commit replies. Verify stale writes are refused, ambiguous submissions reconcile by original key and a keyed provider updates once.
4. Rehearse rolling worker upgrade and rollback with overlapping live registrations from distinct code revisions. Preserve acceptance, results, receipt identity and availability during both transitions. Verify the existing separate guarded schema upgrade and rollback path.
5. Automate local qualification and CI. Reject incomplete or invalid evidence and budget failures. Each restore, failover and partition recovery must finish within 60 seconds with zero lost acknowledged receipts in its controlled window. Record timing boundaries, test history, rollback and limitations. These lab objectives are engineering assumptions.
