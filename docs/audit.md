# Verify administrative audit archives

Use `maple.durable.audit` alongside [ADR-178](adr/178-enterprise-reconciliation.md).
An independent observer must capture privileged operations, failures and denials
even when the database rolls back. Assign consecutive positive sequence numbers
per workspace before export. At a fenced cutover the operator records the
workspace, unique cutover ID, inclusive first and final sequence and each
`Anchor(workspace, cutover, first, last, sha256)` in a separate, access-controlled
immutable register. Check the starting sequence against the preceding checkpoint.
Reject stale or missing registers. Never derive recovery expectations from
the restored archive or accept pins delivered by its writer.

## Local rehearsal

This example simulates separate custody in memory. Replace the example policy
and times with current values supplied by the retention authority.

```python
from maple.durable.audit import Event, archive_eligible, seal, verify, verify_batches

first = Event(8, 110, "op1", "grant", "role2", "allowed")
second = Event(9, 130, "op2", "revoke", "role2", "denied")
data, pin = seal("lab", "c1", (first,))
more, next_pin = seal("lab", "c1", (second,))
verify_batches("lab", "c1", ((data, pin), (more, next_pin)), first=8, last=9)
assert verify(data, pin) == (first,)
assert archive_eligible(data, pin, now=140, retention_seconds=30, held=False)
assert not archive_eligible(more, next_pin, now=180, retention_seconds=30, held=True)
```

All operations are deterministic and perform no I/O.

- `seal` takes a tuple of 1–4,096 ordered events. The ASCII format uses a
  `maple-audit-v1,workspace,cutover` header followed by one line per event
  in constructor order, comma separated with LF after every line. The SHA-256
  pin covers every byte including the final LF. Identifiers use 1–100 ASCII
  letters, digits, underscores or hyphens. Outcomes are `allowed`, `denied` or
  `failed`. Sequence, UTC Unix observation time in seconds, policy time and
  retention seconds are positive integers below 2^63.
- `verify` returns a tuple of events from one batch after validating its
  anchor, sequence, encoding and digest. Cap each archive read at 2 MiB
  plus one byte to detect excess before passing bytes to the verifier.
- `verify_batches` accepts a tuple of up to 128 ordered (bytes, independent
  anchor) pairs. It returns `None` only on complete verification. For larger
  sets record consecutive windows independently and require every window.
- `archive_eligible` verifies the batch and returns true only when the newest
  observation by time has aged at least the required interval and no hold
  applies. Use the longest applicable interval and set `held=True` for any
  record or workspace hold. Stop on unavailable or uncertain policy, clock,
  or hold state. Recheck immediately before copying.

On `DurableError`, retain all evidence, keep writers fenced and alert the audit
owner with only the error code. `AUDIT_GAP` covers sequence or count mismatches
including duplicates and reordering. `AUDIT_ALTERED` indicates changed context
or digest. `INVALID_AUDIT`, `INVALID_WORKSPACE` and `INVALID_AUDIT_POLICY` reject
malformed inputs. A malformed or truncated record may fail before digest checks.

## Custody and restore

Use opaque actor and target IDs for attribution. Keep identity mappings separate.
Never include credentials, human names, message bodies or SQL. Restrict access to
audit personnel, encrypt the source and archive in approved locations and protect
the register separately from both stores and the database. Copy eligible bytes
unchanged, independently retrieve them and rerun `verify_batches` over the full
expected interval using the original pins. Preserve the source. This check
authorizes neither deletion nor resumption. It cannot detect events omitted
before sequencing, dishonest timestamps or replacement of the trusted register.
