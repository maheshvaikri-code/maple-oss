# Recovery verification plan

The current launcher creates a new cluster per environment and seeds workflows, telemetry and credentials. The Designer home retains versions but cannot supply the authoritative run checkpoint. Keeping the whole launcher cluster would also retain unrelated exercises. Replaying submissions from review history would lose in-flight intents and duplicate effects.

Exercise the baseline project, worker and release tests and the guarded upgrade probe first. Use a dedicated execution store to test restart across two independent sessions. Verify reauthorization, duplicate suppression, terminal receipts, stale decisions, pending effects and missing data. Include a no-opt-in regression and private local PostgreSQL. Review the change independently before local release.

First harden existing disposable workers. Check parent liveness before polling and after poll, honor an explicit stop and finish only an already admitted transition. Verify with a simulated parent loss and existing local worker integration tests. This change does not grant any new authority.
