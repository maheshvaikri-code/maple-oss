# ADR 267 · Isolate the browser fleet lab

Keep the portal, extension, signed HTTPS demo and Studio profiles compatible. Give Web its own opt-in Studio profile and loopback HTTP service. A trusted upstream identity verifier maps disposable identities to server-side entitlements. Per-request PostgreSQL checks bind tenant, actor and role with expiring revocable sessions. Shared clients never receive database access. Separate execution workers advance reviewed Python factories through the existing WorkflowTimeline journal. Each transition has a unique request key. Never run browser-provided code. Treat ambiguous execution as pending. Use synthetic context and no model credentials.

Security review boundary · explicit host, origin, size and content checks, restricted static routes, no authenticated URLs or ambient cookies. Synthetic users alone access their tenant. Preserve the approved one-time extension controls.
Data review boundary · private ephemeral storage. Audit administrative and workflow actions, export content-free telemetry. Host owns registrations. No imported executable material.
AI review boundary · deterministic simulation using fixed synthetic data, governed tool reads and capped token estimates. No live provider charges. Distinguish measured usage from simulation in UI and reports.
