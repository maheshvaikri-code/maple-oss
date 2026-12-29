# Phase 43 · Workflow performance and recovery

Choose a test based on the decision you need to make. Use the invoice matrix to examine local thread contention. Use the paired recovery drill to see how long a replacement worker takes to return a previously committed result. Keep the two measurements separate.

## Invoice matrix

Run from a trusted checkout on Linux or macOS with the MAPLE Python development dependencies installed. Use an otherwise idle host and the same interpreter build, CPU limits and power settings for repeated runs.

~~~sh
python -m tools._invoice_matrix
~~~

Each of six rounds visits 2, 4 and 8 worker threads in rotating order. Each width runs in a fresh interpreter with 100 warmups followed by 1,000 timed invoices. Workers alternate synthetic north and south customers. Every run must match the expected tenant, units, price, final bill, workflow identity, completed nodes and status. A failed batch invalidates the entire matrix.

| Measurement | Interpretation |
| --- | --- |
| Workflows per second | 1,000 divided by wall seconds from the worker barrier to batch collection. Excludes graph preparation and outcome validation. |
| p50, p95, p99 | Nearest-rank nanoseconds around individual workflow calls. Includes thread scheduling during the call. |
| CPU | Process CPU nanoseconds for the measured exercise, including graph preparation and validation. Excludes warmup. |
| Peak RSS | Maximum resident bytes over the interpreter lifetime, including imports and warmup. |

Read the per-width summary as medians of six sample statistics. A median of six p99 values differs from a pooled p99. Memory uses the largest observed peak. The work is closed loop and in memory. It excludes network, durable storage and model latency. Compare individual samples before attributing a change to the runtime. For the existing single-width regression check, see [enterprise load](enterprise-verification.md).

The durable CI job requires a complete, valid matrix. Shared runners vary in available CPU, so this step uses a completion and correctness gate. Preserve a controlled baseline separately when setting performance targets.

## Paired worker replacement

Use the [isolated Temporal comparator setup](qa/durable-temporal.md) with its verified CLI on PATH, isolated Python 3.12 environment and PostgreSQL 17 binaries. Use only a disposable local machine with private temporary storage. From the checkout, substitute this command for the single comparison.

~~~sh
env -i HOME="$lab" PATH="$PATH" "$lab/venv/bin/python" -m benchmarks.paired_recovery
~~~

Four pairs alternate the first engine. Each trial starts fresh local databases. Classify an access ticket, check the approval boundary, approve, then stop the posting worker after the provider commits and before acknowledgement. Require exactly two calls with the same key, one visible update and the original result. Deduplication depends on the provider. The test retains private synthetic ledgers for inspection. Keep paths and logs private.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant W as Posting worker
    participant P as Local provider
    participant R as Replacement
    C->>W: Dispatch approved ticket
    W->>P: Commit keyed update
    W--xC: Exit before acknowledgement
    C->>C: Observe exit and start recovery clock
    C->>P: Verify first call
    C->>R: Start replacement
    R->>P: Retry same key
    P-->>R: Original update ID
    R-->>C: Return result and stop clock
    C->>P: Audit both calls and single update
~~~

Setup includes local server preparation. Recovery includes the first audit, worker startup, retry scheduling and result retrieval. MAPLE uses PostgreSQL, a separate reviewer, a one-second lease and polling. Temporal uses a SQLite-backed dev server, an approval signal, a one-second activity timeout and an asynchronous result. See the [method and configuration](qa/durable-temporal.md) for retry details. Four samples describe this local drill only. Production capacity, high availability, authorization parity and vendor rankings require separate evidence.

If a command exits unsuccessfully, discard that run as a measurement. Inspect the local environment and underlying fixture, resolve the cause, then repeat the complete series. Never combine selected successful trials from different runs. Neither report grants release authority.

See the [local measurements and verification history](qa/workflow-benchmarks.md) for a worked example. To withdraw this qualification increment, revert the new matrix job command and its test with both benchmark drivers. Existing workload and single-pair commands remain available.
