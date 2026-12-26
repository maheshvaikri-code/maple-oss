# MAPLE enterprise operations · local operator guide

This private layer adds optional request telemetry and admission control. Each host must opt in. Existing credentials, authorizations, mandatory audit, connector limits and response formats stay in place. Treat operational observations as diagnostics. They cannot prove dispatch, authorize a retry or replace a durable receipt.

For a shared in-process concurrent cost ceiling, pass the same [TenantCapacity](capacity.md#share-a-concurrent-tenant-budget) to each Boundary using the tenant_capacity keyword.

```mermaid
flowchart LR
    Host[Trusted host] --> Config[Tenant and budgets]
    HTTP[Authenticated request] --> Gate[Operations boundary]
    Call[Wrapped agent or connector] --> Gate
    Config --> Gate
    Gate --> Health[Readiness and capacity]
    Health --> Tenant[Optional concurrent tenant budget]
    Tenant --> Budget[Shared local SQLite quotas]
    Budget --> Work[Existing handler and policy]
    Work --> Record[Bounded event recorder]
    Gate -->|Rejection| Record
    Record --> Metrics[Prometheus text]
    Record --> Logs[Private rotating JSON lines]
    Record --> Span[Optional OpenTelemetry tracer]
    Record --> View[Read-only incident report]
```

## Private trial

Use a trusted local account, a new private directory and synthetic requests. Keep one quota file per deployment policy and one log file per process. File permissions do not separate processes running as the same account.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from maple.operations.runtime import Boundary, Failure
from maple.operations.quota import Quota
from maple.operations.telemetry import Recorder, RotatingJSONL
from maple.operations.report import render, report

with TemporaryDirectory() as directory:
    root = Path(directory)
    quota = Quota(root / "budget.db", {"service": 100, "tenant": 20, "actor": 2})
    recorder = Recorder(capacity=256, sink=RotatingJSONL(root / "events.jsonl"))
    ops = Boundary("synthetic", quota=quota, recorder=recorder, max_active=8)
    ops.health.dependency("registry", True)
    assert ops.call("agent", "worker", lambda: 42, cost=2) == 42
    try:
        ops.call("agent", "worker", lambda: 43)
    except Failure as failure:
        assert failure.status == 429
        print(failure.error["code"])
    events = recorder.snapshot()
    assert len(events) == 2
    print(report(events)["components"]["agent"]["severity"])
    (root / "incident.html").write_text(render(events), encoding="utf-8")
    assert ops.health.drain(5)
```

## Lifecycle and ownership

The host owns tenant and actor assignment. Use a separate recorder and health boundary for each trust domain. SQLite quotas share one local file for cross-process enforcement. Configure the same limits and window on all processes. Keep it on a trusted local filesystem. Do not share SQLite over a network mount. A missing file at startup initializes a new budget. Preserve it across restarts and stop before replacing or restoring it. Fixed epoch windows can admit a burst on either side of a boundary.

Admission checks local health and capacity before charging. Each admitted request pays its configured weight even if the application later fails. An unavailable budget store blocks dispatch. The host must decide what each unit means before dispatch. A declared weight is not a metered provider invoice. Maintain existing token and cost accounting in [Observe](observe.md).

Update dependency state from bounded host probes. False closes admission until a healthy result is reported. An unregistered dependency is unchecked. The host owns probe intervals and freshness. Before shutdown stop new traffic, call drain with a finite timeout and verify the result. A timeout leaves admission closed. It does not cancel a running effect. Reconcile uncertain work using [guarded workflow recovery](graph-qualification.md). Resume only with a fresh healthy boundary and the same quota store.

## Attach to an existing host

Call `ops.attach(server)` before starting the host. Use an unstarted RunServer, the first value from Designer's `serve`, or the object returned by MAPLE Web's `create_server` or `platform_server`. No CLI enables enforcement implicitly. Startup example for an existing trusted RunServer registry follows.

```python
from maple.autonomy.server import RunServer, WorkflowRegistry
from maple.operations.runtime import Boundary

server = RunServer(WorkflowRegistry())
ops = Boundary("demo", max_active=8)
ops.attach(server)
with server:
    print(ops.health.snapshot()["ready"])
    assert ops.health.drain(2)
```

This example retains loopback-only access and has no quota. Supply a Quota or SharedQuota to enforce rate budgets. Keep the host's existing authentication configured.

| Boundary | Charged identity | Coverage |
|---|---|---|
| RunServer | Resolved principal ID or shared local fallback | GET and POST, including health requests |
| Graph Designer | Editor or auditor role | API POST. Static assets excluded |
| Web | One gateway identity per tenant | API POST. Existing session validation, rate and concurrency limits still apply |
| Connect, agents, workflows, Bot, Harness | Host-selected opaque actor | Explicit synchronous calls through `ops.call(component, actor, work, cost=1)` |

Authentication failures at a wrapped endpoint are recorded without spending its authenticated quota. The layer does not police TCP connections, malformed HTTP before dispatch or traffic to unwrapped hosts. Use separate upstream connection and abuse controls. Do not present the shared Web identity as per-user billing.

The recorder accepts the labels `run`, `designer`, `web`, `connect`, `agent`, `workflow`, `bot` and `harness`. A nested operation inherits the current trace only within the same Boundary instance. A different instance starts a new trace, and the original trace resumes on return. Each recorder binds to one tenant. Supply a new empty recorder when configuring a boundary for another tenant. Each call creates a request ID. Caller headers do not override either ID. Correlation headers are X-Request-ID and X-Trace-ID. Selected failures include X-MAPLE-Error. Budget exhaustion returns 429 with Retry-After in whole seconds. Capacity, dependency, drain and quota authority failures reject with 503. A body rejected for other reasons can still consume budget.

Pass only synchronous work that raises on failure. Unwrap MAPLE Result errors inside the callable. Do not return coroutines or deferred work. A raised Failure exposes a safe error dictionary with a stable code, message, component, request and trace IDs, retryable flag and optional delay. Use the flag only for pre-dispatch admission failures. Once a handler starts, a timeout or failed audit can hide a completed side effect. Never automatically repeat it. Use the underlying operation's durable key and reconcile first.

## PostgreSQL admission

Provision a dedicated [Connect control store](connect-phase8.md) on one fenced writer. Supply a trusted connection factory with deadlines. Run store.initialize() under the provisioning identity. Construct SharedQuota from maple.operations.shared with the store, a stable deployment name, the same limits and window on every instance. Call its initialize() once during provisioning. Pass the constructed quota into each Boundary. The table persists across application restarts. Consumer processes must never recreate a missing policy automatically.

Service is a per-component budget across the deployment. Tenant spans all components. Actor is scoped to its tenant across components. You can enable a subset of these three dimensions. Use opaque ASCII identifiers. The actor key is a deterministic digest, which remains linkable. Keep tenant labels private. HTTP costs one unit. Explicit calls can request larger integer weights. A weight above the smallest configured budget cannot fit and is rejected. Nested wrapped calls each consume their own weight.

One PostgreSQL control document serializes admission per deployment. The database clock defines fixed windows. Use a new deployment identifier only after draining the old configuration and accounting for remaining budgets. SQLite caps active labels at 65,536 and PostgreSQL at 4,096 within the control store's one MiB document bound. Exhausted label capacity rejects new identities. A missing, malformed or policy-mismatched authority blocks work. Inspect the writer, clock, permissions, policy revision and database health before reopening. Never reset counters to clear an incident.

## Telemetry, checks and incident response

Use recorder.prometheus() for process-lifetime text counters. Component and status labels are bounded. Watch sink and trace error counters independently. Supplying a host tracer requires the optional OpenTelemetry API and a compatible SDK or tracer supplied by the host. The adapter uses the generated trace ID with a non-recording parent. No SDK, exporter or listener is installed by this feature.

Each record contains only the two correlation IDs, component, status, start time and duration in milliseconds. Memory holds 1,024 events by default. RotatingJSONL defaults to one MiB per file and three backups. Use one writer, a private directory and an independent retention policy for backups and exported reports. Rotation limits volume. Idle files may remain indefinitely. Establish explicit expiry and verify deletion for logs, quotas, reports, Observe ledgers and all backups. Rotation is not crash-atomic. A callback runs synchronously, must be bounded and thread-safe, and must never log inputs or raise sensitive content into another logger. Export failures count separately without replaying work.

Use `publish(ops, ledger, "ops")` from maple.operations.observe to project a snapshot into a matching tenant's Observe ledger. Reserve a dedicated producer. Tool observations use operation component labels. Export before the recorder rolls over. A partial export may commit earlier batches. Identical event IDs deduplicate on replay. Never pool recorders across tenants. Keep the authoritative audit trail separately.

For repeatable incident triage use a closed JSONL snapshot, at most 10,000 complete records of up to 1,024 bytes each. Run in a private directory.

```sh
umask 077
python -m maple.operations events.jsonl --format html > incident.html
python -m maple.operations events.jsonl --request-id "$REQUEST_ID"
python -m maple.operations events.jsonl --target 0.99 --format check
```

The request filter narrows event details while retaining component totals. A check exits 0 within budget, 1 if any component exceeds budget and 2 for missing data or invalid input. Schedule checks in your existing monitoring system. Verify expected component presence and snapshot freshness separately. No page is sent automatically.

| Signal | First action |
|---|---|
| SEV1, all observed requests failed | Confirm the sample and availability, page the on-call owner and update every 15 minutes |
| SEV2, allowance exceeded | Pause rollout, review rejection and failure counts, engage the owner within 30 minutes |
| SEV3, failures within budget | Review failures within one business day |
| Missing or stale data | Check collection, clocks, sink health and file rotation before interpreting service health |

Availability counts 429 and 5xx as failures. Remaining budget is the whole number of allowed failures minus observed failures. These are snapshot objectives, not contractual uptime. Keep separate windows for unrelated workloads. A small sample can trigger a high severity.

## Rollback

Close admission, wait for active handlers, reconcile uncertain effects and retain private budgets and audit evidence. Revert only after equivalent mandatory limits are in place. A previously unprotected installation has no automatic replacement for these optional quotas. Confirm legacy clients, grants and connector controls before restoring traffic. See [qualification](qa/enterprise-operations.md).
