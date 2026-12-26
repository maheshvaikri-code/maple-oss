# Phase 7 · Enterprise performance and scalability

Choose a limit at the resource it protects. The in-memory task queue controls pending tasks. Operations controls work admitted to a tenant on one process. The PostgreSQL authority controls durable workspace admission. Each worker pool can bound its own reusable sessions.

## Share a concurrent tenant budget

```python
from maple.operations.runtime import Boundary, Failure, TenantCapacity

capacity = TenantCapacity(3)
agent = Boundary("blue", tenant_capacity=capacity)
workflow = Boundary("blue", tenant_capacity=capacity)
other = Boundary("green", tenant_capacity=capacity)

with agent.request("agent") as request:
    if not request.admit("worker", cost=2):
        raise Failure(request, request.status, rejected=True)
    try:
        workflow.call("workflow", "worker", lambda: "unexpected", cost=2)
    except Failure as exc:
        if exc.status != 429:
            raise
    else:
        raise AssertionError("over budget")
    other.call("agent", "worker", lambda: "ok", cost=3)
    request.status = 200

workflow.call("workflow", "worker", lambda: "ok", cost=3)
```

Supply opaque tenant and actor labels and costs from trusted host policy. Use one thread-safe TenantCapacity object for all boundaries sharing a budget. Each tenant independently receives the same positive integer limit below 2³¹. A request costs one by default. Capacity is released when the request context exits, including failures. The object tracks only active tenants. Separate processes and separate limiter instances have separate budgets.

| Condition | Result |
| --- | --- |
| No available health slot, draining or failed dependency | 503 |
| Request cost exceeds the tenant ceiling | 400 |
| Tenant temporarily lacks capacity | 429 before rate budget is spent, with no fixed retry delay |
| Rate budget exhausted | 429 with the existing rate window hint |

Omitting tenant_capacity or passing None preserves prior admission. Keep the fixed-window quota for cross-process rate enforcement. Reserve enough capacity for nested calls, which each count independently. See [enterprise operations](enterprise-operations.md).

## Bound worker connections

Pass the optional keyword `connection_limit=2` to [run_pool](agent-pools.md) to allow at most two reusable PostgreSQL sessions for that invocation. The range is 1–32, independent of handler count. None or omission opens one connection per transaction. Use a concrete Database configuration for this mode. Invalid settings raise DurableError with INVALID_POOL.

Each session has one owning thread. A worker checks out a session for registration, withdrawal, claims, renewal or completion. The pool holds no database session on behalf of a handler while that handler runs. Checkout waits up to ten seconds, then raises POOL_TIMEOUT. A slow authority can delay heartbeats. Size checkout concurrency against the shortest lease and leave headroom for other clients.

```mermaid
sequenceDiagram
    participant W as Worker slot
    participant P as Session owner
    participant D as PostgreSQL
    W->>P: Request worker transaction
    P->>D: Execute and commit
    alt Confirmed commit
        P->>D: DISCARD ALL
        P-->>W: Return result after reset
    else Failure or uncertain commit
        P->>P: Dispose of session
        P-->>W: Report error without replay
    end
```

Each pool has a single database identity. Setup, administrative calls, independent submitters and other pools require their own connections. Budget the sum across every process. On drain, slots withdraw before sessions close. A failure during reset can surface after a successful commit. Reconcile durable state before retrying writes. A blocked handler can delay drain.

## Queue behavior

TaskQueue serves eligible work in strict priority order and preserves enqueue order within each priority, including a retry deferred by a filter. Continuous higher-priority work can starve lower priorities. A full queue refuses every priority. Cancelling or directly claiming a queued task frees its slot. Removing a non-head item can take linear time.

Each in-memory priority heap caches up to 256 absent task types, each at most 256 UTF-8 bytes. A cold miss can scan the heap. Repeated misses skip it while the negative entry is valid. Submission, retry and status restoration invalidate matching entries. Capability mismatches never establish absence. No credentials, grants or payloads are cached. Use queue operations for state changes. Direct edits to live task IDs, types or status bypass queue tracking. File-backed snapshots rebuild without the miss cache.

## Qualification and rollback

Run the capacity step of runtime-quality and the private PostgreSQL job in the durable workflow. [Local evidence](qa/capacity.md) includes the burst, timings and limitations. Compare only like workloads. A short same-host burst does not establish production throughput.

To disable reuse, signal the pool stop event, wait for withdrawals, check outstanding receipts and start a fresh pool without connection_limit. Drain affected boundaries before replacing them. Keep equivalent upstream quotas if tenant isolation is required. Rolling back queue behavior requires the prior qualified build after draining pending work. No schema change is required.
