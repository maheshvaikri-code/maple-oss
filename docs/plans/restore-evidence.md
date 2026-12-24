# Restore evidence · G2

[Brief](../briefs/restore-evidence.md) · [ADR-177](../adr/177-restore-evidence.md).
Use existing Database._transaction, DurableError and PostgreSQL 17.
Independent modules, no changes to core initialization or SQL installers.

1. maple/durable/_inventory.py provides inventory(db, workspace)
   returning dict[str, tuple[int,str]] with exactly grants, runs, tasks,
   events, definitions, capacity, mail, coordination, succession. Each
   value is a count and lowercase SHA-256 hex digest. Include granted
   login availability in grants. Use explicit stable ordering, canonical
   JSONB text under fixed server settings, bounded batches and trusted
   operator permissions. Test in tests/durable/test_inventory.py.
2. maple/durable/evidence.py provides capture(db, workspace) -> bytes
   and compare(db, workspace, reference: bytes, *, expected_sha256: str)
   -> tuple[str,...] sorted changed categories. Empty means equal.
   Validate exact reference shape, version, workspace, digest, counts
   and byte cap of 16384 before any DB access. Use DurableError. CLI via
   python -m maple.durable.evidence capture WORKSPACE writes exact bytes
   to stdout. compare WORKSPACE FILE --sha256 HEX prints JSON
   {"matched":true,"changed":[]} or equivalent mismatch. Exit 0 matched,
   1 changed, 2 error. No secrets or raw exceptions. Unit tests in
   tests/durable/test_evidence.py. Import inventory lazily if needed.
3. tests/durable/test_restore_evidence.py exercises all three new APIs
   on a stopped copy using the two source points in R3. Run direct and
   packaged verification. No active writers during comparison.
4. Independent review and full regression. Stop using the optional tool
   to roll back. Preserve references, grants and ledgers for operators.
