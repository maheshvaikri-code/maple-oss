# ADR 225 · Bound work near its owner

Use the queue lock to protect derived task availability. A type-only negative lookup can avoid repeatedly popping and reinserting a whole heap. Bound cache keys and invalidate on insertion. Keep strict priority and document starvation risk. Cancellation must free room even without a consumer. Baseline 1,000 bulk tasks and 101 urgent misses on macOS Python 3.12 gave p50 0.61571 ms and p95 0.64254 ms. A replacement submission after cancellation failed.

Charge concurrent work to a host-owned tenant identity separately from fixed window spending. Never derive priority or tenant from untrusted input. No cluster-wide concurrency claim.

Keep opt-in PostgreSQL sessions local to a single run_pool call. Pool only worker transactions, keep role and transport fixed and use a finite wait. Never retry a transaction automatically. Keep fresh sessions for privileged setup. Treat shutdown and failure as disposal boundaries. No durable schema change.

Use an isolated local PostgreSQL cluster with spawned processes to test contention without contacting production. Record total end-to-end latency including queue waits. Gate correctness, resource counts and gross performance regressions. Hardware-specific numbers are observations.
