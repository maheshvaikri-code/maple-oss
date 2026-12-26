# Core runtime resilience

Use these limits to size a RunServer instance and to plan restarts. They apply separately to each local HTTP listener and each enterprise mTLS listener. Designer, Web, other services and upstream proxy queues have separate limits.

| Resource | Bound | Behavior at the limit |
| --- | --- | --- |
| Accepted connections | 32 workers per listener | Close excess sockets before spawning a thread or negotiating TLS. A client may see EOF or reset without an HTTP status. |
| Request input | 10 seconds from worker allocation | Close incomplete handshakes, headers and bodies. The listener checks deadlines about every 50 ms. Sending a byte periodically cannot renew this budget. |
| Shutdown | 2 seconds of grace after listener shutdown | Close incomplete input first. Let admitted work finish, then disconnect any remaining peers. Restart of the same instance waits for worker exit by rejecting early start attempts. |
| Delayed retries | 1,024 per executor including active requeue | One timer worker handles due tasks. Duplicate pending IDs and overload return an error result. |
| Executor stop | Up to 5 seconds waiting for the worker | Discard pending timers and signal dependency waits. Explicit start restores admission. Failure counts remain. |

Budget two socket descriptors per active connection plus the listener and application resources. A saturated listener can refuse health checks too. Track client resets, task recovery errors and queue depth together. Reduce upstream concurrency first. Check blocked dependencies before adding capacity. Tenant quotas and application admission checks still apply after transport admission.

## Failure and recovery

Use CircuitBreaker.execute for concurrent calls. Half-open probes reserve capacity until they return. Exceptions count as failures and propagate. A result from an older circuit generation cannot undo a subsequent trip or reset. Manual controls still act on the current generation.

Use retry only for idempotent operations. RetryOptions.max_attempts includes the initial call. A missing error allowlist permits ordinary failures. The helper stops on retryable=false, outcome=unknown, COMMIT_UNCONFIRMED, OUTCOME_UNKNOWN or UNKNOWN_OUTCOME, including a wrapped error. Invalid budgets and invalid or unrepresentable sleeps raise ValueError. The generic backoff helper remains uncapped unless configured. The task executor applies its own maximum after jitter and scaling.

A lost response can hide a successful write. Reconcile against the authoritative task, receipt or event history before resubmitting. RunClient performs no automatic replay. Its timeout controls socket waits. Neither network deadlines nor shutdown can cancel arbitrary synchronous application code. Set deadlines on each downstream call. A blocked requeue can delay other timers.

## Restart and rollback

1. Stop producers and remove the listener from rotation. Record pending task IDs and outstanding writes.
2. Close the server and stop the executor. Verify completion of external callbacks separately. In-memory timers do not survive stop or process failure.
3. Reconcile outstanding work with durable state. Restart only after previous writers have exited. For rollback use the prior qualified build with compatible storage. This phase changes no schema. Earlier builds lack these admission limits, so keep upstream concurrency bounded.
4. Verify health and one authenticated operation before restoring traffic. Run the runtime-quality resilience step locally or in CI with development and security extras. See the [qualification record](qa/resilience.md) and [design decision](adr/224-resilience.md).
