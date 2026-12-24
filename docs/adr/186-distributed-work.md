# ADR 186 · Reuse the durable authority for distributed execution
Never serialize or load executable handlers from the wire. Use private
preview modules. Static graphs compile to immutable stages and use locally
configured pure worker handlers. Reject unsupported structures before
admission. Use request keys for retry and stable producer sequences for
reconciliation. Mailbox pressure applies only to workspaces explicitly
configured by the owner. Enforce admission in SQL and serialize per tenant,
preserving identical replay, conflict, and reply behavior. No destructive
expiry, permission expansion or exceptions to the workspace boundary.
G1 security scope covers the existing trusted PostgreSQL and worker model.
