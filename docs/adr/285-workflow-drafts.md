# 285 · Workflow drafts

Extend ADR 284 with private editable draft files. Keep only the current name, ordered step fields and test budget in each file. No undo history, session material, review secrets, submitted evidence or executable handlers. Cap input at 64 KiB and 64 steps. Incomplete names and blank fields are valid work in progress. Existing validation still gates export and review. Browser download requests cannot prove a file reached disk. Keep the navigation warning until a confirmed save or reopen. No automatic cross-project persistence.

A bounded author session library holds 128 independent snapshots in JavaScript memory across page navigation. A save appends and never overwrites. Reject further saves at capacity. Opening a file or restoring a revision establishes the clean baseline for undo and redo. Clear the library on session replacement. No new endpoint or browser storage.
