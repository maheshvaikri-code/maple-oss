# Durable recovery pilot retrospective · 2026-12-23

The local branch adds scoped discovery, TLS database access, transactional
workflow ownership, recovery controls and a packaged demo. G4 and G5
identified problems before distribution. The external release remains held.

## What changed after verification

* A response delayed beyond lease expiry exposed a stale dispatch. The
  original tests checked database completion but missed the gap before a
  handler starts. Measure the entire claim round trip and recheck ownership
  immediately before dispatch. Retain provider idempotency as a separate
  constraint.
* Failure of one branch left unreachable siblings active. Run-level tests
  missed task-level invariants. Check both generation exhaustion paths and
  stale renewals of siblings. Add a mixed-version partial join test.
* Admission previously bounded bytes without counting unfinished runs.
  Concurrent capacity and replay tests now check both limits.
* Malformed text, lost connection cleanup and missing recovery guidance
  surfaced in independent probes. Keep negative tests at the SQL, Python
  and process boundaries.

## Follow-through

The dedicated PostgreSQL CI job rejects skipped or empty results. The
security job includes the optional driver. Continue to keep independent
receipt and provider ledgers. The next milestone requires a second host,
a controlled failure lab and sustained-load resources. Do not infer a
production service objective from a short, local benchmark.

## Recovery drill follow-up

A stopped database and an isolated worker exercise different guarantees.
Use separate scenarios in CI. Stop the old writer before manual promotion,
verify the entire receipt set before starting a replacement, and probe
the stale generation while its successor is still active. Retain the
independent provider ledger to distinguish delivery attempts from effects.
The one-host setup still shares a clock, power supply and storage domain.
