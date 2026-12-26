# Phase 6 · Core runtime resilience

Base d3db7d2. Local candidate with no new dependencies, external service calls, deployment or public signature changes.

1. Bound local and enterprise RunServer request workers before spawning, enforce finite network waits including stalled TLS, reject excess connections and drain active work on close with a finite grace period. No unauthorized dispatch or automatic replay. Preserve valid HTTP response contracts.
2. Isolate concurrent CircuitBreaker.execute calls. Enforce the configured half-open probe limit. Exceptions must release probes and propagate. Late completions cannot close a newer open circuit. Preserve manual controls and monotonic time.
3. Bound delayed retry scheduling in FaultTolerantExecutor, avoid thread-per-delay, prevent duplicate pending retries, interrupt waits on stop, isolate callback failures and avoid stale work after restart. Preserve retry limits and existing operation semantics.
4. Validate retry configuration and computed delays. Prevent backoff overflow from bypassing caps. Preserve valid caller choices and stop on explicit no-retry or uncertain outcomes. No automatic new retries.
5. Verify with injected failures, real local listeners, deterministic concurrency tests, CI evidence, operator guidance and independent review. Arbitrary synchronous handlers cannot be forcibly cancelled safely. No distributed fencing or production claims.
