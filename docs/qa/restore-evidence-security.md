# Restore evidence security review

**G5 sign-off granted** · 2026-12-23 · Security Reviewer

Reviewed `af6a81a..999476f` and the subsequent CLI fix (Git blob
`4adb30c`), regression tests and revised operator guide. Excluded the
unrelated README change. The G4 ambiguous-help finding is resolved for
comparisons. Standalone help still returns success. Automation must pass
the documented positional separator and verify the parsed match result.

## Trust boundaries

- The operator supplies a protected reference file and an independent
  cutover pin. The byte cap and pin check precede decoding. Reconstructing
  the exact document rejects extra fields, duplicates and type coercion.
  A stale reference paired with its own stale pin remains an operational
  risk. Check the independent record and keep writers fenced.
- The read-only snapshot checks the session user's scoped grant and
  requires full table visibility. Fixed SQL fragments use bound workspace
  values. Server cursors return batches of 512 row fingerprints. The
  database connection retains its statement, lock and socket timeouts.
- Manifests expose workspace, counts and digests. Restrict access to
  prevent inference. Error output omits database details and arguments.
  The drill uses private temporary storage, local sockets and subprocess
  argument lists. Test role names derive from UUID hex or fixed literals.
- A pattern scan of added lines in outgoing history and working changes
  covered key headers, common token formats, URLs and password assignments.
  The sole match in each was the synthetic password canary in the CLI test.
  No runtime dependency changes.

## Independent checks

Isolated PostgreSQL 17 with the cold-copy drill enabled. pytest-asyncio
warned about the unset default fixture loop scope.

```console
$ python -m pytest tests/durable/test_evidence.py tests/durable/test_inventory.py tests/durable/test_restore_evidence.py -q -o addopts= -rs --tb=short
...............................                                          [100%]
31 passed in 2.39s
$ python -m maple.durable.evidence compare --help nonexistent --sha256 bad
Check arguments, reference, pin and database access. See --help.
$ echo "$?"
2
$ pip-audit --local --progress-spinner off
No known vulnerabilities found
```

A separate private cluster used a non-owner login with SELECT on all
tables and an operator grant. After a successful capture, enabling row
security on events with no read policy caused the next capture to fail.

```text
unfiltered capture succeeded
filtered capture: FORBIDDEN
```
