# Execution, capacity and evaluation
- Phase 8. Compile a validated static Workflow topology to immutable durable
  stages. Direct edges, bounded pure fan-out, deterministic joins. Reject
  unsupported branches, cycles and policies. Verify separate worker
  identities, crash/replacement, final output and idempotent resubmission.
- Phase 10. An optional workspace pending-mail limit enforced by the
  exchange function. Verify concurrent submissions, unauthorized callers,
  same-key and conflicting retries, reply release, separation and upgrades.
- Phase 11. Schedule pure evaluation cases using DurableClient and ingest
  complete outcomes in order into the existing EvaluationLedger. Verify
  multiple workers, partial batch recovery, duplicate and conflicting
  replays, missing outcomes and restart. No new API commitments.
- Phase 9 production election depends on independent fencing. Phase 12
  requires a frozen workload, hosted CI and a separately timed endurance
  window. Local evidence cannot replace those external gates.
