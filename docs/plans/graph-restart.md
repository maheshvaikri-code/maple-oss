# Recovery verification plan

The current launcher creates a new cluster per environment and seeds workflows, telemetry and credentials. The Designer home retains versions but cannot supply the authoritative run checkpoint. Keeping the whole launcher cluster would also retain unrelated exercises. Replaying submissions from review history would lose in-flight intents and duplicate effects.

Exercise the baseline project, worker and release tests and the guarded upgrade probe first. Use a dedicated execution store to test restart across two independent sessions. Verify reauthorization, duplicate suppression, terminal receipts, stale decisions, pending effects and missing data. Include a no-opt-in regression and private local PostgreSQL. Review the change independently before local release.

First harden existing disposable workers. Check parent liveness before polling and after poll, honor an explicit stop and finish only an already admitted transition. Verify with a simulated parent loss and existing local worker integration tests. This change does not grant any new authority.

## Frozen integration contracts

1. tests/_studio_graph_cluster.py implements execution(home, stack, tenant, workspace, environment) returning (Database, bool) for the isolated workflows owner and whether reopening. Use home.path and home._store("shared") to check a persisted scope marker. Use a 64-hex directory label and dedicated disposable socket. First initialization includes owner.install() on workflows. Lifecycle initializes graph roles on first use only.
2. tests/studio_lab.py passes optional execution and reopened keywords to Lifecycle. Home accepts recover=True only for persistent local mode. Source authorization still checks the original workflows socket, separate from the execution socket. Preserve exact pin and require independent reapproval before reattachment. No automatic dispatch. Reissue pending decision IDs, clear consumed authority and isolate uncertain effects. Test via two real launcher calls with fresh keys, identical versions and stale requests.
3. A separate synthetic site probe uses fixed in-memory arithmetic via private subprocess pipes. Keep database and gate authority local. No external command or connection in repository defaults.

## Scheduled test · three-host graph recovery

Recorded 2027-01-01. **Scheduled on demand, date open.** Run only when requested with a fresh operator monitoring window and [capacity checks](pool-site.md#admission-checks). The Mac coordinates the synthetic checkpoint, aroora runs the scoped first task and the KVM runs one capped second task. Record the result in [qualification evidence](../qa/graph-restart.md). No automatic run or current reservation.
