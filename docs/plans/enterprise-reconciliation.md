# G2 · independent work packages

[Brief](../briefs/enterprise-reconciliation.md) and [ADR](../adr/178-enterprise-reconciliation.md).

1. E1 maple/durable/reconcile.py, tests/durable/test_reconcile.py,
   docs/reconcile.md. Provide reconcile(db, workspace, reference: bytes, *,
   expected_sha256: str) returning tuple of sorted differing categories,
   empty on match. Versioned strict JSON with workspace and cutover,
   immutable client receipt IDs, principal and submission key, mail recipient
   and reply acknowledgement, exact grant tuples with login status.
   Scoped operator and direct visibility in one read-only snapshot. Missing
   inputs fail closed. Independent receipts are a lower bound. Test live.
2. E2 maple/durable/audit.py, tests/durable/test_audit.py, docs/audit.md.
   Provide deterministic bounded batch sealing of ordered minimal events
   supplied by independent observer, verification against external anchor
   including workspace, cutover and expected range, and hold-aware retention
   evaluation. Test tamper, reorder, omissions, rollback and archive restore.
   No database access or storage service. Document API and examples.
3. E3 tools/durable_identity_drill.py, tests/durable/test_identity_drill.py,
   docs/identity-drill.md. Use private PostgreSQL 17, test gate
   MAPLE_TEST_HARNESS_DRILL=1. Exercise active credential revocation and
   rotation, old writer fencing and promotion with independent receipts.
   Include a separate-host verification procedure and limitations.
4. E4 fresh G4/G5, source and installed qualification, regression and local kit.
   Revert by retiring the optional checks while retaining evidence and fences.
