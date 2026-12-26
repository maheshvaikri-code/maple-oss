# Phase 8 retrospective · 2026-12-26

Local G0–G7 records and [test evidence](../qa/assurance.md) cover the six scenarios. No production changes.

## Keep

Test both completed and queued work. Corrupt a separate backup copy, verify the restored tree before startup and compare independent logical records before dispatch. Validate actual claim owners and histories through worker overlap. Retain explicit error paths for a lost commit response.

## Gaps and causes

The baseline restore and failover checks were individually green. Their timers stopped at intermediate milestones because reconciliation, dispatch and reseeding had originally been qualified separately. Combining those durations would have understated time to a verified result. Phase 8 measures through application verification instead. CI now rejects absent scenarios, invalid counts, over-budget observations and incomplete upgrade stages.

A successful synthetic drill alone cannot establish continuous service. The worker probes sample each transition, while the database partition and exclusion exercises share one OS trust boundary. Use separate multi-host validation before extending the claims. Stored raw lab evidence also requires private retention controls. No doctrine changes proposed.
