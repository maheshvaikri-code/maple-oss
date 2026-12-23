# ADR-173 · Harness as a client of existing MAPLE contracts

Accepted for local preview · Chief Architect · December 23

Use a lazy CLI branch and a dedicated Python namespace. The SDK runs
explicit, trusted tool calls through Tool.execute. Evaluate outcome and
trajectory against expectations. Keep transient values in process and
return a separate safe report. A trusted host owns handlers and approval
callbacks. A budget limits declared work before dispatch. A deadline
cannot undo in-flight effects.

Keep the recovery drill in a disposable PostgreSQL cluster with its own
Unix socket, independent synthetic application roles and SQLite provider.
Use the same database contracts as ordinary workers. Reading an existing
receipt is separate from running the drill. Avoid another scheduler,
receipt store or credential format. A replay against an opaque provider
without evidence would be unsafe. Route the operator to reconciliation.

G1 governance decisions for the local scope

- Head of AI · deterministic expected values and tool order, no model judge.
- CISO · trusted handlers only, deny absent approval, no ambient database
  access for the drill, no sensitive values in reports.
- Head of Data · no persistent SDK logs, synthetic retained drill data only.
  Authorized receipt status stays in PostgreSQL. No schema changes.
