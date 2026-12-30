# ADR 265 · Immutable historical branches

Durable stores task results and events. Graph checkpoints contain state. A new append-only index captures a completed synthetic workflow without changing Core runs, approvals or leases. Use a dedicated private PostgreSQL lab database and scoped IDs. Reconstruction reads persisted evidence. Replay never calls a handler. A fork copies a verified prefix and runs a fixed offline suffix in a new lineage. The original remains addressable. There is no in-place rewind.

AI governance · The fixture models are deterministic local transformations. They do not contact a service. Usage and cost are simulated. Retain recorded outputs on replay and charge no new model work for reused steps.

Data governance · Keep synthetic inputs, returned offers, decisions, stage provenance and lineage in the lab only. No raw credentials, prompt import, customer data or automatic migration. Discard the lab on exit. Keep only redacted test reports.

Security governance · A branch is a simulation. It cannot call an arbitrary tool, approve, publish or place an order. Every branch requires fresh review. Sessions and database ownership are trusted locally, tenant selection is server-side for interactive access. Reject incomplete history and changed requests that reuse a key. Rollback stops the lab. No Core schema replacement or SDK version change.
