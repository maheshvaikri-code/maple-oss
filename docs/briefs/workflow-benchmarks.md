# Phase 43 · Comparable local workload evidence

Class L. Operators choosing a pilot need repeated, correctness-checked measurements on the same machine. The approved roadmap calls for performance qualification.

1. Exercise the existing two-tenant MAPLE invoice workflow across 2, 4 and 8 threads with warmup and balanced ordering. Validate every invoice and report latency distribution, throughput, CPU and peak memory with explicit units. Test malformed samples, failures, bounds and aggregation.
2. Run the same keyed crash recovery case on MAPLE and Temporal with fresh disposable databases and counterbalanced order. Require approval, one update and two identical-key calls per recovery. Test invalid outcomes and ordering.
3. Require a bounded local invoice matrix in hosted durable qualification. Record actual observations, measurement boundaries and failure behavior. Retain existing gates and release blockers.

Only synthetic local runs. No customer workload, remote database, new dependencies, runtime changes, public SDK, release, full-rate soak or vendor superiority claim. Assume a trusted stable checkout and operator-controlled environments. No governance change or regulated data.
