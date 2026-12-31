# ADR 266 · Separate evidence from execution

Use native Workflow checkpoints for arbitrary host-defined graphs. Collect the initial state and each committed transition. Keep one immutable record per execution segment. A replay reads evidence. A rerun, fork or answer to an interrupt starts a child with a new run ID. Only the host selects a versioned workflow factory. Its handlers must be safe for simulation. A database record can never specify a callable, destination or credential.

Reserve each request in PostgreSQL before calling the host. Never hold a transaction across inference. Unconfirmed executions remain reserved. A digest binds each record to tenant, parent revision and request intent. A host owns its database connection, actor and tenant assignments. PostgreSQL supports private sockets or verified TLS. Archive is a reversible lifecycle change with no destructive purge.

AI governance · Only explicitly selected host adapters may generate new text. Keep local model tests synthetic, bounded and separate from imported histories. No paid model.
Data governance · Use a separate versioned journal. Retain only approved state, evidence and lineage. Operators choose retention age and review holds. Historical imports are inspection only.
Security governance · No calls from imported code, no untrusted pickle, no raw database or credential import. Host-defined code is trusted, not sandboxed. Uncertain outcomes require independent investigation.
