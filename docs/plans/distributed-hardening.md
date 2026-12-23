# Distributed development packages

Graphify unavailable. Reviewed transport factory and durable SQL directly.
Independent opt-in namespaces. No shared writes or new dependencies.

- P1 maple/broker/secure_nats.py and tests/broker/test_secure_nats.py.
  A dedicated asynchronous channel uses Core Message, configured directed
  links, existing separation policy and exact broker ACLs. Test real TLS
  loopback and denial paths. Preserve metadata for trace propagation.
- P2 maple/durable/readiness.py and tests/durable/test_readiness.py.
  Assess promotion evidence and report retention candidates without writes.
  Verify against temporary PostgreSQL. No schema changes.
- P3 maple/durable/coordination.py with embedded additive SQL installed
  explicitly, tests/durable/test_coordination.py. Workspace memory CAS
  and fenced task handoff using authorized database identities. No changes
  to existing workflows, schema installer or run ownership semantics.
- P4 maple/monitoring/distributed.py and tests/monitoring/test_distributed.py.
  Trace context on plain metadata dictionaries, bounded event replay and
  evaluation summaries. No external collector.
- P5 integrated proof, independent reviews, tests, install and limitations.
  Roll back by stopping optional clients, preserving data and returning to
  the prior wheel. Keep the full-rate soak deferred.
- P6 [Enterprise Hardening](enterprise-hardening.md) verifies control
  behavior across these modules.
