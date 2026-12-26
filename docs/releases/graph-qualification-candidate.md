# Phase 8 · Private qualification decision

Accept the guarded workflow roadmap through Phase 8 for private local synthetic use. See [evidence and revision mapping](../qa/graph-qualification.md), [operator guide](../graph-qualification.md) and [changelog](../../CHANGELOG.md). No package publication, remote deployment, merge, tag or version bump. Built artifacts use the checkout's existing metadata and must stay private.

| Decision | Evidence or requirement |
|---|---|
| Local upgrade rehearsal | Passed against 7783d26. Preserve schema and switch clients only after drain and reconciliation. Keep the compatible inspector. |
| Worker handoff and contention | One approval, one synthetic dispatch and one persisted completion in the tested race. |
| Designer review | Chrome keyboard and touch emulation passed. Manual assistive technology and physical device checks remain open. |
| Data boundary | Synthetic inputs only. Establish and exercise access, retention and disposal across lab files, ledgers, checkpoints and backups before expanding scope. |
| Release | Hold for a versioned release candidate, fresh Python and Node advisory checks, exact-revision CI, skip disposition and explicit publication approval. |
| Operational claims | Cross-host qualification and the deferred 24-hour soak require separate trials. No production availability claim. |

For a failed trial stop admission, isolate the affected workspace and follow [rollback and reconciliation](../graph-qualification.md#rollback-and-reconciliation). Preserve receipts and any outstanding intents. Escalate if evidence is missing or the current writer cannot be fenced.
