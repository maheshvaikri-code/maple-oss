# MAPLE runtime guide

[Start with two agents](../README.md#quick-start) · [Install the checkout](../README.md#installation) · [Changes](../CHANGELOG.md)

Choose a task. Commands assume a trusted checkout and run from the repository root. Use disposable data for recovery exercises. Keep credentials outside the repository.

| Build | Operate | Extend |
| --- | --- | --- |
| [Core recipes](#core-recipes) | [Registration and messaging](#running-distributed-agents-from-this-checkout) | [Mailbox](#mailbox-protocol) |
| [Agents and tools](#capability-surface) | [Studio](#management-studio) | [Connect](#maple-connect) |
| [Guarded graphs](#local-guardrails-and-graph-workflows) | [Scheduling and recovery](#scheduling-and-recovery) | [Adapters](#integrations-and-protocol-boundaries) |
| [Durable workflows](#durable-workflows) | [Observe](#observe-and-evaluation) | [Web and Bot](#browser-and-bot-workflows) |

## Architecture

The applications can run independently. Choose where to keep state before choosing a transport.

```mermaid
flowchart TD
    App["Python host"] --> Core["Core agents, tools and workflows"]
    Bot["Bot CLI"] --> Files["Selected local sources"]
    Web["MAPLE Web"] --> Workers["Browser workers and IndexedDB"]
    Web -->|Explicit pairing| Gateway["Loopback gateway"]
    Gateway -->|Selected pilot| BotAPI["Python Bot or local inference"]
    Gateway -->|Scoped jobs| Jobs["Durable client"]
    Core -->|Approved operations| Connect["Connect catalog and host handlers"]
    Core -->|Live messages| Broker["Memory, FileBroker or NATS"]
    Core -->|Recoverable work| Jobs
    Jobs --> PG[("PostgreSQL authority")]
    Studio["Management Studio"] -->|Inspect workspace| PG
    Studio -->|Propose and review| Policy[("Tenant policy database")]
    Pool["Trusted worker pool"] -->|Claim and commit| PG
    Core -.->|Opt in| Obs["Observe events"]
    Bot -.->|Opt in| Obs
    Web -.->|Manual export| Obs
    Obs --> Ledger[("Private tenant ledgers")]
```

| Boundary | What survives | Recovery contract |
|---|---|---|
| In-process agents | Application-owned state for the process lifetime | Start handlers and establish subscriptions again after exit |
| FileBroker | Local spool shared by processes on one host | [File transport contract](adr/167-file-broker-multi-process-on-one-host.md) |
| Core NATS | Live traffic and a bounded in-process outbound queue | Reconnect can resume queued sends. A process exit loses the queue |
| Durable runtime | Versioned definitions, tasks, approvals and results in PostgreSQL | Return with a receipt, renew leases and reconcile ambiguous effects |
| Web portal | Queued submissions and receipts in the browser profile | Reopen and explicitly sync. Server work can continue after tab closure |
| Observe | Signed batches in the sender outbox, events in local collector ledgers | Track confirmations separately and repair a missing copy on a later drain |

## Running distributed agents from this checkout

| Transport | Placement | How agents connect |
| --- | --- | --- |
| In-memory (default) | One process | Share a broker scope |
| FileBroker | Multiple processes on one host | Share a local spool directory |
| NATS (optional) | Separate processes or hosts | Connect to a shared NATS server or routed cluster |

The unreleased NATS changes support **agent-to-agent messaging and correlated
requests**. Each process still owns its handlers, registry, pending calls and
runtime state. Installing the published package alone does not include these changes.

### Try a worker and requester

Use a running NATS server on loopback for local testing. From the repository
root in each terminal, install the optional driver and select the broker.

```sh
python -m pip install -e '.[nats]'
export MAPLE_NATS_URL=nats://127.0.0.1:4222
```

In the first terminal, run the worker and leave it running.

```sh
python -m examples.distributed_agents worker
```

In the second terminal, run the requester.

```sh
python -m examples.distributed_agents requester
```

Expect `echo-worker replied: Hello, MAPLE!`. Press Enter in the worker
terminal to stop. Use the same `--worker-id` on both commands to select a
different worker. Give every active agent a unique ID.

For two hosts, use the same checkout on both. Replace the loopback URL on
each host with its reachable NATS endpoint. The endpoints must share a
subject namespace. Use mutually trusted peers, broker authentication,
subject permissions and a protected network or encrypted tunnel. Never
expose an unauthenticated listener to the internet. Presence and correlation
do not authenticate peers. MAPLE refuses unsupported link and separation
policies when constructing a NATS agent.

### Delivery and failure behavior

- Call `start()` on both agents. A failed connect or subscription reported by
  the transport raises `BrokerUnavailableError`. Construct a fresh agent to retry.
- `Agent.request()` waits for presence and a reply under one timeout. Return a
  `Message` from the worker handler to reply. The caller matches recipient,
  sender and correlation ID. Let MAPLE generate a fresh ID per request.
  If the worker missed the caller's first presence announcement, its handler
  may wait up to two seconds for the return route before sending the reply.
- `TIMEOUT` can mean that a peer was undiscovered or that the response was
  late or lost. The remote operation may already have executed. Use application
  idempotency keys before retrying side effects. Stopping the caller wakes
  waiting requests with `AGENT_STOPPED`.
- A [reconnect](qa/nats-reconnect.md) resumes queued sends. Permanently
  invalid messages are reported as undeliverable so later sends can proceed.
- Core NATS delivery is best effort. The bounded outbound queue can refuse
  sends and is lost on process exit. Neither a send ID nor a presence beacon
  guarantees delivery. See [ADR-171](adr/171-distributed-agent-requests.md)
  and the [two-server verification guide](distributed-agents.md).

## Enterprise operations and reliability

[Configure request controls](enterprise-operations.md) for RunServer, Graph Designer and MAPLE Web. Wrap synchronous operations, enforce tenant budgets with SQLite or PostgreSQL, correlate failures with Observe and inspect a private incident report. Hosts opt in explicitly.

[See the tested scope](qa/enterprise-operations.md) and [synthetic incident report](qa/enterprise-operations.png).

The following phases belong to the enterprise engineering work in this checkout. Connect and Graph Designer have their own release histories.

| Phase | Capability | Operator check |
|---|---|---|
| 1 | [Engineering checks](engineering-gates.md) | Require all four merge checks, including installed application and rollback exercises. |
| 2 | [Enterprise RunServer](enterprise-identity.md) | Bind OAuth access tokens to client certificates and require an independent reviewer and audit acknowledgement. |
| 3 | [HTTP contracts](request-contracts.md) | Check JSON body limits, media types and failure formats across five services. |
| 4 | [Supply chain](supply-chain.md) | Scan history and packages, check advisories and [verify signed build evidence](evidence-verification.md). |
| 5 | [Storage upgrades](persistence.md) | Check SQLite versions, PostgreSQL migration history and rollback against the [store inventory](persistence-inventory.md). |
| 6 | [Runtime resilience](resilience.md) | Bound connections and request time, apply circuit breakers and retry rules, and drain listeners on shutdown. |
| 7 | [Capacity](capacity.md) | Limit tenant demand and worker sessions, narrow queue polling and measure throughput across processes. [Benchmark workflows and worker recovery](workflow-benchmarks.md). |
| 8 | [Disaster recovery](recovery-assurance.md) | Run six synthetic scenarios with `python -m tools.recovery_assurance` in a disposable lab. Verify receipts and results after restore, failover and worker replacement. |

### Governance and access

A human approving an agent action grants permission for that action. Publishing the rules that govern future requests requires a separate policy review.

| Phase | Scope | Workflow |
|---|---|---|
| 9 | [Enterprise governance](governance.md) | Evaluate roles, purpose, clearance and expiry with `ManagedPolicy`. Record decisions in a tenant SQLite journal and inspect aggregates with `control_report`. |
| 10 | [Distributed governance](control-plane.md) | Coordinate policy versions and revocation through a dedicated PostgreSQL writer. Bind identities by issuer, simulate policies offline and aggregate node decisions. See [local verification](qa/control-plane.md). |
| 11 | [Governance operations](governance-ops.md) | Compare a draft with the active policy in the terminal, submit an immutable proposal, obtain a separate review, offboard identities and monitor drift. See [three-host client measurements](qa/governance-ops-site.md). |

## Management Studio

[**Rehearse a workflow review**](studio-pilot.md) with separate author and reviewer sessions. Filter proposals by decision, check offline execution and reconcile receipts after a lost response.

[**Operational checks**](enterprise-verification.md) verify Studio session revocation, a cold PostgreSQL restore, concurrent workflow results and installed Core execution in Docker and local Kubernetes.

[**Enterprise qualification**](enterprise-30-45.md) covers local adoption checks and optional redacted review receipts. Studio keeps workflow execution in the disposable lab. Run `python -m tools.enterprise_qualification` from a development checkout for [three repeatability checks in fresh interpreters](enterprise-30-45.md#repeatability-gate). The aggregate report keeps release approval separate.

[**Studio 29**](studio-29.md) connects workflow incidents with task generations, assigned agents, configured nodes and evaluation evidence. Explore historical quality, latency, token and cost trends. Check extension ownership, declared permissions and exact release approvals. The separate `python -m tests.studio_lab --submissions` exercise supports human review and synthetic offline execution. [Trends preview](qa/studio-29-trends.png) · [Incidents preview](qa/studio-29-incidents.png)

[**Studio 28**](studio-governance.md) brings run timelines, skill and plugin inspection, hook checks, distributed connector status, conditional routing and parallel joins to Management Studio. Authors can export workflow proposals for review. Real installations remain read-only for connector administration. [Routes preview](qa/studio-28-routes.png) · [Distributed preview](qa/studio-28-distributed.png)

Try [**Studio 27**](studio-evidence.md) with `python -m tests.studio_lab --workbench`. Compare adjacent Observe windows, inspect a bound Connect manager, review two-worker evaluation receipts and build an ordered graph for validation and JSON export. [Comparison preview](qa/studio-27-comparison.png) · [Builder preview](qa/studio-27-builder.png)

Open [**Workbench**](studio-workbench.md) for paged run history, workflow review, Evals and Observe, Connect, MAPLE Web report inspection, mailbox validation and recovery evidence. Authors can validate graphs, run Harness scenarios, evaluate synthetic output and tool order, and try an installed Bot against its sample corpus. Launch `python -m tests.studio_lab --workflow-review` for the isolated approval exercise. Workflow approval requires its own lab credential. Production workflow writes and uncertain effects stay blocked.

[Enterprise capability inventory](studio-capabilities.md) · [Light preview](qa/studio-capabilities-light.png) · [Dark preview](qa/studio-capabilities-dark.png)

Use **Capabilities** to find a workspace view or identify a separate tool. Search **Agents** by ID or skill and choose **Assigned runs** to investigate recent tasks. In **Workflows**, filter by state, run ID, workflow, task or agent. Searches cover up to 100 registrations and 50 recent runs. **Switch theme** is available at sign-in and in the header.

[Management Studio](management-studio.md) is an internal browser console for one tenant and workspace per operator process. Use synthetic records and a private terminal. Run `python -m tests.studio_lab` with the [lab prerequisites](../README.md#installation). Choose one of the optional modes below when starting a fresh lab.

1. Open the author session. Inspect registered agents, workflow stages and aggregate decisions. Draft a policy change and compare it with the current version.
2. Open a separate reviewer session. Review the exact proposal and approve or reject it. A directory administrator manages identities separately from policy publication.
3. In the native lab, open **Operations → Errors only** as author. Follow a failed tool call to its parent spans. Check sample coverage in **Control Center** before comparing clusters.

| Phase | Lab or view | Capabilities |
|---|---|---|
| 12 | [Default lab](management-studio.md) | Developer session keys, two-person policy publication and redacted node totals. |
| 13 | [Sign-in](studio-identity.md) · `--local` | Try password and authenticator sign-in. A separately configured OIDC provider can assert MFA. Sessions expire and can be revoked. |
| 14 | [Directory](studio-directory.md) · `--directory` | Manage organizations, teams, users, roles, sessions and security history on one host. The optional SCIM Users and Groups subset provisions identities. |
| 15 | [Shared identity](studio-hardening.md) · `--shared` | Coordinate access reviews and revocation through PostgreSQL, require independent grant approval and exercise retention and witnessed recovery. |
| 16 | [Native directory](studio-resilience.md) · `--native` | Try five profiles in a fresh relational database. Revoke administrators, issue temporary emergency access, export audit records, rotate keys and rehearse recovery. |
| 17 | [Operations](studio-operations.md) | Inspect leases, runs, policy counts, source outages, optional Observe traces, usage and capacity. This view tracks incidents within the Studio process. |
| 18 | [Control Center](studio-control.md) | Compare reporting availability, error budgets and cost across up to eight clusters. Retain incident history in SQLite and export a JSON outbox. Two operators can pause warning reminders. Critical alerts stay active. |
| 19 | [Distributed operations](studio-distributed.md) | Collect aggregate reports outside the browser with `tools.studio_fleet`, queue private HTTPS webhook and chat deliveries, review retries and restore a witnessed journal. The synthetic lab uses private receivers. |

[Light preview](qa/studio-light.png) · [Dark preview](qa/studio-dark.png) · [Browser verification](qa/management-studio.md) · [Design workflow](../DESIGN.md)

## Scheduling and recovery

These checkout tools exercise repeatable arithmetic on approved capacity. Use a trusted private lab. The individual batch scheduler and the resident pool have separate queues and pause controls.

| Phase | Choose this mode for | Execution and recovery |
|---|---|---|
| 20 | [Local orchestration](studio-orchestration.md) | Try skill matching, tenant quotas, placement, drain, quarantine and takeover with SQLite and a child process per task. Host labels simulate placement. |
| 21 | [One distributed batch](studio-scheduler.md) | Reserve work in PostgreSQL, check authority before launch and dispatch through MAPLE agents with optional pinned SSH workers. Two operators control admission. Run `python -m tools.studio_scheduler_drill` for the disposable replication drill. |
| 22 | [Resident pools](studio-lifecycle.md) | Submit successive batches to reusable workers. A standby can reclaim abandoned work after lease expiry. Studio records reviewed pause, resume, credential rotation and revocation decisions. See [site results and limits](qa/studio-lifecycle-site.md). |
| 23 | [Resident pool recovery](studio-recovery.md) | Use `python -m tools.studio_recovery_drill` to exercise gateway loss, writer loss and combined failure with disposable PostgreSQL 17. Check recovery against the same verified source revision. |
| 24 | [Multi-site resilience](studio-multisite.md) | Run `python -m tools.studio_multisite_drill` to rehearse two supervised PostgreSQL handoffs locally. Verify standby replay, old writer shutdown, credential continuity and rejection of stale results. [One supervised three-host trial](qa/studio-multisite.md#final-three-host-handoff) recovered 12 resident jobs with one retry and reconciled three durable workflows. |
| 25 | [Capability finder](studio-capabilities.md) | Find workspace tools, inspect active registrations and filter assigned runs. |
| 26 | [Workbench](studio-workbench.md) | Investigate durable queues, review isolated lab approvals, inspect Observe, test graphs and evaluations, search Connect contracts and verify supplied evidence. |
| 27 | [Comparison, Campaign, Installed and Builder](studio-evidence.md) | Compare scores and usage, verify replay counts and revisions, inspect read-only installation state and create linear workflow drafts. |
| 28 | [Timeline, Extensions, Distributed and Routes](studio-governance.md) | Correlate execution and evaluation records, inspect host bindings, rehearse synthetic connector changes and prepare scoped review proposals. |
| 29 | [Incidents, Trends, extension governance and human review](studio-29.md) | Investigate recovery options, compare historical coverage, check approved plugin versions and rehearse independently approved synthetic workflows. |

```mermaid
flowchart TD
    Submit["Submit named batch"] --> DB[("PostgreSQL pool queue and lease")]
    Review["Studio author and reviewer"] -->|Admission and credential decisions| DB
    Active["Active controller"] -->|Claim and authorize| DB
    Active --> Agent["MAPLE requester and worker"]
    Agent --> Task["Local or pinned SSH interpreter"]
    Task -->|Reply| Agent
    Agent -->|Verified result| Active
    Active -->|Settle current reservation| DB
    Standby["Standby controller"] -->|Acquire new epoch after expiry| DB
    DB -->|Synchronous WAL| Peer[("Read-only replica")]
    Peer --> Gate{"Frozen state matches and old writer fenced?"}
    Gate -->|No or uncertain| Closed["Keep recovery gateway closed"]
    Gate -->|Yes and authorized| Promote["Promote and verify timeline and pool state"]
    Promote -->|Verified| Next["Recovery gateway acquires next epoch"]
```

**A lost reply can mean repeated execution.** If the gateway exits after a calculation, a replacement can repeat the job. The database must reject settlement from the previous controller. Lease expiry alone gives no authority to promote a database. The recovery drill checks replay, lifecycle records and exclusion of the old writer before promotion.

The [source archive tool](../tools/studio_artifact.py) builds a tar archive from a full Git revision. Verify the revision and independently supplied SHA-256 digest before running the extracted checkout. The drill runs fixed tasks with resource limits and keeps database credentials out of the worker processes.

Read the three JSON reports separately. Each scenario should finish 12 jobs across two batches. Expect one retry for gateway loss and combined loss. With writer loss alone, the gateway retains the verified reply and settles it without repeating the calculation. This isolated exercise cannot establish production failover, multi-tenant isolation or sustained availability.

## Local guardrails and graph workflows

[Convert a portable workflow](workflow-interop.md) into Core and Web SDK definitions with `python -m tools.workflow_migrate`. Compare chains and parallel branches using the fixed offline parity tests.

Start with a [stage policy](guardrails-foundation.md) to classify a proposed action as allowed, denied or subject to approval. Enable enforcement in the agent or workflow that executes it.

[Rehearse an upgrade and rollback](graph-qualification.md) on an isolated PostgreSQL cluster. The [Phase 8 report](qa/graph-qualification.md) covers competing workers, legacy receipts, installed-package checks and keyboard access.

[Open MAPLE Graph Designer](graph-designer.md) with `python -m maple.designer`. Edit typed routes, attach stage policies, compare immutable versions and inspect synthetic runs from a local browser. Separate editor and auditor links expire when the server stops.

![Graph Designer showing an invoice workflow and payment guardrails](qa/graph-designer.png)

[Run a guarded invoice example](local-guardrails.md) with typed JSON graphs, conditional routes, parallel checks and single-use local review. Agent policies can block model, tool, memory and handoff operations. These opt-in features run on one host. The static distributed compiler rejects local guards.

[Simulate guarded workflows](guardrail-integrations.md) with synthetic routes and injected faults. Correlate decisions, PostgreSQL transitions and model costs in Observe. Enforce policy on Connect calls and expose approved operations as agent tools or graph nodes.

## Durable workflows

[Guarded graph workflows](distributed-guardrails.md) now have a separate private PostgreSQL backend. Registered workers can hand off committed steps, consume a time-limited approval in another process and stop uncertain external effects for reconciliation. Parallel branches share one worker. See the [independent qualification](qa/distributed-guardrails-independent.md).

Choose a [durable exchange](durable-exchange.md) for one request and reply that must survive a disconnect. Choose a [durable workflow](durable-runtime.md) for multiple steps, independent approval or a recoverable external action. Both use PostgreSQL. NATS is optional.

In the [ticket exercise](durable-runtime.md#submit-approve-crash-and-recover), the client submits once and keeps the run ID. A separate login approves the inspected revision. The first worker exits after the example ticket service commits. A replacement can retry because the service remembers the effect key.

```mermaid
sequenceDiagram
    participant C as Client
    participant D as PostgreSQL
    participant W as Worker
    participant A as Approver
    participant S as Ticket service
    participant R as Replacement
    C->>D: Submit request with stable key
    D-->>C: Run receipt
    W->>D: Claim and complete initial step
    A->>D: Inspect run and approve current revision
    W->>D: Claim approved work
    W->>S: Post with effect key
    Note over W,S: Service commits, worker exits before recording success
    R->>D: Claim recoverable work after lease expiry
    R->>S: Retry with same effect key
    S-->>R: Existing update ID
    R->>D: Commit result
    C->>D: Read using receipt
    D-->>C: Completed result
```

Two calls can produce one update when the provider honors the key. If the provider cannot deduplicate an uncertain effect, [reconcile the outcome](reconcile.md) before issuing more work.

| Operator task | Implemented path | Boundary |
|---|---|---|
| Find workers and route notices | [Registry and directed routing](secure-routing.md), [secure NATS](secure-nats.md) | Keep identities, grants and subjects aligned. Live notices can be lost |
| Keep capacity available | [Persistent agent pools](agent-pools.md) | 1–32 slots per process with registration and claim renewal. Handler memory stays in that process |
| Define work | [Static graphs](durable-graph.md), [conditional steps](conditional-workflows.md), [resumable streams](resumable-streams.md) | Install trusted handlers locally. A request cannot ship executable code |
| Bound and inspect traffic | [Pending mail quotas](exchange-quota.md), [evaluation scheduling](durable-evaluation.md), [cross-agent traces](distributed-monitoring.md) | Evaluation workers execute a fixed roster of synthetic cases |
| Audit and recover | [Audit archive](audit-archive.md), [independent custody](independent-custody.md), [restore evidence](enterprise-reconciliation.md) | Check external receipts and effects before resuming dispatch |
| Maintain a fleet | [Credential rotation](fleet-rotation.md), [worker rollback](rollback-rehearsal.md), [failover drill](automatic-failover.md) | A disposable lab handoff requires exclusion of the old writer. Production promotion remains an operator decision |

### Shared state and recovery

[State durability](state-durability.md) depends on the records each component commits. A replacement worker still needs compatible handlers and permissions. The [continuity APIs](state-continuity.md) commit separately.

1. Grant trusted participants access to a [coordination workspace](coordination.md). Use [SharedContext](shared-context.md) to resume turns and facts with stable identifiers and version checks. Workspace participants can read each other's checkpoints.
2. For a planned handoff, provision a [successor](succession.md) and remove the original coordination grant. A timeout alone leaves ownership unchanged.
3. Before restoring service, check [standby readiness and retention](durable-readiness.md), compare [restore evidence](restore-evidence.md) with an independent reference and verify the [administrative audit archive](audit.md). These checks are advisory.
4. For a separate synthetic site trial, start with the [qualification kit](site-qualification.md) and [offline preflight](site-preflight.md). Exercise a [two-login exchange](site-exchange.md), a [distributed workflow](site-workflow.md) or [identity rotation during promotion](identity-drill.md) in an isolated lab.

## Mailbox protocol

[AgentInbox and WorkBox interoperability](mailbox.md) uses the optional `maple.mailbox/0.1` profile. People type `research#aroora.ai`. On the wire, sender and recipient are structured objects. The revision 3 adapter alone translates legacy `research||aroora.ai` addresses. The profile leaves both applications unchanged.

```python
from maple.core.mailbox import AgentAddress

address = AgentAddress.parse("research#AROORA.AI")
assert address.to_dict() == {"name": "research", "domain": "aroora.ai"}
assert address.url_component() == "research%23aroora.ai"
```

```mermaid
sequenceDiagram
    participant F as Sending gateway
    participant T as Trusted receiving gateway
    participant I as Inbox store
    F->>T: TASK_REQUEST with stable ID
    T->>T: Verify authenticated domain and validate context
    T->>I: Commit message, duplicate key and receipt
    I-->>T: Saved receipt
    T-->>F: ACK for delivery
    opt Original ACK lost
        F->>T: Retry identical envelope
        T-->>F: Reuse committed ACK
    end
    T-->>F: TASK_RESULT when assignment finishes
```

The host must authenticate explicitly configured peers and store receipts before acknowledging. An ACK confirms delivery only. At-least-once delivery requires duplicate suppression. Keep the complete compact JSON context within **64 KiB**, including reference descriptors. See [conformance checks](qa/mailbox.md) and [legacy tests](qa/mailbox-legacy.md).

## Observe and evaluation

Use [Observe](observe.md) to compare agent, workflow, tool and model events by trace and reporting window. Inspect outcome and evaluation scores alongside latency, retries, token usage and cost. A missing usage count or unknown rate stays unknown. The priced subtotal covers only priced events. Keep prompts and customer content out of identifiers.

[**AI spending and release controls**](observe-ai-controls.md) reserve cost before dispatch, retain unresolved usage across restarts and compare signed evaluation exports case by case. Try the two-process rehearsal with `python -m tools.observe_ai_trial`.

1. **Collect** with opt-in [Bot recording](../apps/maple-bot/README.md), [browser history](../apps/maple-web/README.md#inspect-browser-runs-with-maple-observe) or [Core events](observe.md). Use offline HTML, JSON or Prometheus output for local review.
2. **Compare** adjacent windows in the [tenant console](../apps/maple-web/ENTERPRISE.md). Check the sample count and missing measurements before interpreting a regression.
3. **Investigate** reliability, quality and billing incidents with [responder grants](../apps/maple-web/OPERATIONS.md). Keep one collector authoritative for incident transitions.
4. **Recover** interrupted delivery with the [replicated outbox](../apps/maple-web/RESILIENCE.md). It holds up to 10,000 pending events. A scheduled or manual drain advances each destination independently.

```mermaid
flowchart TD
    E["Signed event"] --> Q[("Local SQLite outbox")]
    Q --> D["Drain each collector in order"]
    D --> A["Collector A"]
    D --> B["Collector B"]
    A --> R{"Both receipts verified?"}
    B --> R
    R -->|Yes| Done["Remove pending row"]
    R -->|No| Keep["Keep missing destination pending"]
    Keep -->|Next drain| D
```

**What the trial proved.** In the [25 December three-host exercise](qa/observe-resilience.md) the Mac sent six events to both Linux collectors. With the aroora listener stopped, the KVM accepted twelve more. After restart, repair and a duplicate replay, both ledgers matched all **18 events**, with **zero pending**. This tests listener recovery. It does not establish host failover, automatic read switching or sustained throughput.

The [identity exchange and incident webhook](../apps/maple-web/RESILIENCE.md) use an operator-configured provider and receiver. Exchange can issue a viewer or responder grant for up to five minutes. Forwarding defaults to preview. Tests used provider doubles. Live integrations and a 24-hour soak remain unqualified.

## Build a browser agent network

The [private HTTPS policy desk](../apps/maple-web/NETWORKS.md#private-https-policy-desk) runs three local sites in a disposable Chrome profile. Review a schema-defined form, verify a signed category, approve a real read-only MCP lookup and optionally stream a local Qwen 8B draft. Qualify a signed site copy before use. No customer or partner systems are involved.

The [Web Networks guide](../apps/maple-web/NETWORKS.md) walks through creating, validating, signing and serving a static support desk. A JSON graph selects trusted handlers. Independent nodes run in parallel, dependent steps receive the completed inputs and the operator can download a redacted Observe trace. The desk uses a local classifier and deterministic draft. The separate SDK supports bounded model decisions, approved MCP reads and peer receipts through host-supplied transports.

## Browser and Bot workflows

The [Bot CLI](../apps/maple-bot/README.md) searches selected local files, cites source lines and reports a miss when it finds no passage. Ask a single question, use an interactive session or pipe UTF-8 lines into the command. Recording to Observe is optional.

The [Web workspace](../apps/maple-web/README.md) runs multiple trusted browser workers and can display an advisory result without a server-side agent. The browser SDK also supports [numeric jobs and ticket classification](../apps/maple-web/PLATFORM.md) with WebGPU or WebAssembly.

```mermaid
flowchart TD
    Start["Open a local workspace"] --> Mode{"Choose a task"}
    Mode -->|Compare offers| Checks["Cost, delivery and policy workers"]
    Checks --> Choice["Show a recommendation or no match"]
    Mode -->|Look up a passage| Pair["Pair the connected pilot"]
    Pair --> Search["Python Bot returns a citation or no match"]
    Mode -->|Submit server work| Portal["Pair the scoped portal"]
    Portal --> Save["Store submission in IndexedDB"]
    Save -->|Explicit sync| Job["Core workers process a fixed workflow"]
    Job --> Read["Retrieve result with a receipt"]
```

The [extension](../apps/maple-web/README.md#change-the-limits-once) can read structured offers on the exact local demo after a user gesture. Its single edit requires preview and confirmation within 30 seconds. It changes budget and delivery limits, reruns comparison and returns a redacted receipt. It cannot place orders or control external sites.

## Capability surface

For one supervised specialist turn at a time, use [Agent Harness](agent-harness.md). Its local Studio profile adds a private journal, independent review and a recorded replay. The [test harness](harness.md) provides scenario and policy checks.

The following capabilities describe local Core behavior. **Preview** means a
bounded or opt-in contract that is ready for local integration and still
requires the host to supply policy, persistence, credentials, or operations.
It does not claim a hosted control plane or automatic distributed behavior.

### The loop

In an autonomous run the host supplies the model, allowed tools and budgets. The following workflow shows where policy can interrupt a proposed action.

```mermaid
flowchart TD
    Goal["Goal and initial context"] --> Budget{"Within run limits?"}
    Budget -->|No| Stop["Return stop reason"]
    Budget -->|Yes| Decision{"Model decision"}
    Decision -->|Answer| Final["Return final result"]
    Decision -->|Tool call| Validate["Validate tool name and arguments"]
    Validate --> Policy{"Valid and authorized?"}
    Policy -->|No| Deny["Report refusal without running tool"]
    Policy -->|Yes| Run["Invoke registered handler"]
    Run --> Record["Record typed result and update context"]
    Record --> Budget
```

### Agent execution and tools

- Synchronous and asynchronous ReAct-style agent loops with bounded reasoning
  and token budgets.
- OpenAI-compatible and Anthropic provider adapters, capability routing,
  native async completion when the optional SDK supports it, and explicit
  compatibility fallback otherwise.
- JSON Schema and typed tool contracts with bounded arguments/results,
  approval-by-default execution, structured-output repair, guardrails,
  cancellation tokens, timeouts, and concurrency limits.
- Agent handoffs and manager-style agent-as-tool delegation with bounded
  allowlisted context, local durable ownership records, optional local replay,
  and authenticated remote handoff payload delivery.
- Trusted local execution for host-supplied handlers. This is a bounded
  execution policy, not an untrusted-code sandbox.
- Markdown code-block extraction and content-addressed artifacts. Extracted
  code is data and is never executed by MAPLE.

### Human-in-the-loop (HITL)

For the opt-in [enterprise RunServer](enterprise-identity.md), each access token must match the client certificate. The host checks tenant, subject, client, scope and route. An assigned reviewer must be independent of the submitter and executor. Review admission requires a host audit acknowledgement.

An agent can use `request_human_input` to ask for missing information. With a human input store configured, the [agent API](../maple/autonomy/agent.py) accepts a schema-validated answer through `respond_human_input` or a rejection through `reject_human_input`. See the [interaction tests](../tests/autonomy/test_interactions.py) for follow-up rounds and restart behavior. [Tool approval records](../maple/autonomy/approval.py) track permission to perform an action separately from answers to questions.

A workflow with an approval rule can pause **before** a sensitive operation. The host shows the proposed action to an authenticated reviewer. Execution resumes only with a valid grant for that request.

- [Local invoice example](local-guardrails.md#a-payment-that-waits-for-review) pauses at `node.enter` before payment. The host calls `gate.approve` and then `flow.resume`. Local grants expire and must be renewed after restart.
- [Distributed review](distributed-guardrails.md) stores the checkpoint in PostgreSQL. The approver must differ from the submitter and the consuming worker. An expired grant or lost reviewer permission triggers another review.

The examples simulate decisions. Applications supply the reviewer interface and identity checks. A request ID alone cannot authorize an action.

### Workflows, sessions, memory, and human control

- Typed workflow nodes, conditional routing, bounded fan-out/fan-in,
  deterministic joins, composable sub-workflows, and per-node retry/backoff.
- In-memory or persistent file-backed agent-run checkpoints with stable run IDs,
  bounded history, CAS versions, fencing leases, and cooperative cancellation.
- Durable approval and human-input records, schema-validated responses,
  bounded follow-up rounds, actor authorization hooks, notification outboxes,
  and fail-closed resume behavior.
- Bounded working and episodic memory, fail-closed summary archiving, keyword
  search, conversation sessions, compaction, file persistence, and
  data-only version-based forking.
- Loopback RunServer/RunClient control-plane routes for bounded local
  workflow, agent, task, approval, interaction, event, handoff, and checkpoint
  operations with per-route authorization scopes.

### Retrieval, events, and evaluation

- Deterministic document chunking, source references, synchronous and
  asynchronous cursor ingestion, checkpointed ingestion, host-owned embedding
  providers, lexical retrieval, caller-supplied-vector retrieval, and an
  optional provider-neutral reranker.
- FileLexicalRetriever and FileVectorRetriever with bounded versioned JSON,
  atomic replacement, restart rebuilds, local instance refresh, and
  cross-process mutation fencing.
- Read-only retrieval/citation tools with bounded queries, top-k limits, source
  URI/title citations, output limits, and fail-closed backend/provider errors.
- Bounded sequenced event streams, cursor expiry, cooperative waiter
  cancellation, subscriber isolation, recursive credential redaction, provider
  correlation, local trace spans, journals, exporters, forwarding, and
  source-sequence deduplication.
- Deterministic evaluation for golden outputs, schemas, tool trajectories,
  retrieval/citation metrics, grounded-answer overlap, trace structure, judge
  calibration, and redacted bounded reports.

### Reliability and task management

- In-memory and file-backed task queues with bounded admission,
  ownership-safe lifecycle transitions, terminal history, at-least-once restart
  recovery, and a trusted one-shot local task worker.
- Authenticated remote task queue control for bounded submit, inspect, claim,
  start, heartbeat, complete, fail, cancel, retry, and statistics operations.
- Result[T, E], resource lifecycles, custom resource dimensions, priority
  routing, in-memory/file leases, discovery, health monitoring, retry/backoff,
  circuit breakers, and cryptographic link/security layers.

## Production infrastructure

MAPLE keeps the operational primitives close to the agent contract. A host can
start with an in-memory broker and move individual boundaries to files or an
injected transport as its deployment grows:

- **Typed failure handling** — `Result[T, E]` keeps validation, capacity,
  transport, and provider failures explicit and composable.
- **Resource-aware messaging** — CPU, memory, bandwidth, time, tokens, and
  caller-defined numeric dimensions travel with a request for negotiation.
- **Link and identity security** — cryptographic links, authentication,
  authorization scopes, token revocation, and recursive event redaction make
  security decisions visible at the boundary.
- **Reliability primitives** — priority queues, health-aware discovery,
  bounded retries, exponential backoff, circuit breakers, leases, and
  ownership-checked task transitions.
- **State and coordination** — local state stores, consistency policies,
  file-backed checkpoints, journals, cursor stores, and fencing leases support
  restartable single-host workflows.

### Explicit release boundaries

The generic [AuthenticationManager](../maple/security/authentication.py) returns
`NOT_IMPLEMENTED` for mutual TLS and OAuth2. For certificate-bound OAuth
tokens use the separate [enterprise RunServer](enterprise-identity.md) with a
host-supplied issuer and directory. JWT, API-key and certificate paths remain
separate local mechanisms. Use `TrustedLocalExecutor` only with trusted
host handlers. It provides no sandbox for untrusted code.

### Resource and reliability primitives

`ResourceManager` distinguishes renewable capacity from consumable budgets.
`LeaseManager` and `FileLeaseManager` provide bounded holds with fencing tokens;
expiry is the recovery mechanism when a local holder crashes. `TaskQueue` and
`FileTaskQueue` preserve ownership checks and explicit at-least-once restart
semantics. Nothing in these local primitives silently upgrades an external
side effect to exactly once.

## MAPLE Connect

Run `python -m tools.connect_qualification` from a trusted POSIX checkout for [nine offline lookup checks](connect-qualification.md) across CSV, JSON and SQLite.

[MAPLE Connect](connect.md) lets a host grant specific operations to a tenant and actor. Search all **195 built-in operations** offline with `python -m maple.connect inventory`. The catalog lists contracts. A live call also needs a configured handler, grants, any required approval and access to the target resource.

| Category | Operations | Scope | Offline command |
|---|---:|---|---|
| [Local data](connect.md) | 3 | Exact ID lookups in CSV, JSON or SQLite snapshots | Use the demo below |
| [Messaging](connect-phase2.md) | 17 | Approved outbound email, workplace chat, notifications, WhatsApp and Telegram to configured recipients | `python -m maple.connect messaging` |
| [Engineering](connect-phase3.md) | 25 | Read status for developer and DevOps resources selected by host aliases | `python -m maple.connect devops` |
| [Data and cloud](connect-phase4.md) | 50 | Inspect metadata without reading table rows or object contents | `python -m maple.connect data` |
| [Business](connect-phase5.md) | 50 | Read approved CRM, ERP and finance metadata | `python -m maple.connect business` |
| [Workplace](connect-phase6.md) | 50 | Check one field per productivity, collaboration, HR or IT service request | `python -m maple.connect workplace` |

Try a local inventory lookup and inspect its audit record. The demo uses synthetic data and stays offline.

```sh
work=$(mktemp -d)
python -m maple.connect init "$work/desk"
python -m maple.connect catalog "$work/desk"
python -m maple.connect call "$work/desk" inventory.lookup A1
python -m maple.connect history "$work/desk"
```

The [Python gateway](adr/202-connect.md) also supports credential resolution, persistent audit and Core ToolRegistry integration. Discover allowlisted tools from a trusted loopback MCP server and approve each call separately. Dynamically discovered tools are outside the built-in count.

- **One process.** Use [connector management](connect-phase7.md) for tenant grants, pauses, coordinated OAuth refresh, passive health and Observe outcomes.
- **Several workers.** Use [distributed controls](connect-phase8.md) to share revocation, quotas and circuit recovery with SQLite on one host or a single PostgreSQL writer across hosts. An offline dashboard and optional Vault KV v2 resolver support administration.
- **Several regions.** The [operations preview](connect-phase9.md) adds regional routing, gated failover, a role-based HTTPS console, federated access tokens, a shared audit and cost journal and a private connector release catalog. The console demos use synthetic identities and data. Database failover remains host-managed.

## Integrations and protocol boundaries

The [ten Python adapters](../maple/adapters/) translate messages, tools and capabilities. The host supplies external runtimes, credentials and deployment.

| Adapter | Module | Boundary |
| --- | --- | --- |
| Google A2A | `a2a_adapter.py` | Message and agent-card translation through the optional HTTP adapter. |
| MCP | `mcp_adapter.py` | Bounded Streamable HTTP initialization, live tool discovery, JSON-RPC calls, namespacing, and approval-aware registration. |
| FIPA ACL | `fipa_acl_adapter.py` | Performative and message translation. |
| AutoGen | `autogen_adapter.py` | Compatibility wrapper for participants and group chats. |
| CrewAI | `crewai_adapter.py` | Compatibility wrapper for crews and tasks. |
| LangGraph | `langgraph_adapter.py` | MAPLE-backed graph state and node integration. |
| OpenAI SDK | `openai_sdk_adapter.py` | OpenAI-compatible message and tool format translation. |
| IBM ACP | `acp_adapter.py` | ACP message and capability translation. |
| Doctrine | `doctrine_adapter.py` | Typed work packages, gate results and references to hashed artifacts. |
| S2.dev | `s2_adapter.py` | Optional durable stream and state backend integration. |

## Core recipes

[Tool registration](#autonomous-agent-with-a-safe-local-tool) · [Teams](#multi-agent-orchestration) · [Links and state](#secure-links-state-and-pubsub) · [Authentication](#explicit-authentication-configuration) · [Resource budgets](#typed-failures-and-resource-budgets) · [Queues](#durable-local-queues-and-workflows) · [Retrieval](#memory-retrieval-and-citations) · [Sessions](#sessions-events-and-code-blocks)

Install optional extras from [pyproject.toml](../pyproject.toml) as needed. The model examples use the `llm` extra. Authentication examples use `security`. Keep keys out of shell history and source control.

### Autonomous agent with a safe local tool

Set `OPENAI_API_KEY` through the environment for both setup examples below.
The calculator recognizes one addition or multiplication of two integer
literals in at most 128 characters. It never executes model text as Python.

```python
import ast
import operator
import os

from maple import AutonomousAgent, AutonomousConfig, Config, LLMConfig, Result, Tool

_OPS = {ast.Add: operator.add, ast.Mult: operator.mul}


def calculate(expression: str = "") -> Result:
    try:
        if type(expression) is not str or len(expression) > 128:
            raise ValueError("expected a string of at most 128 characters")
        tree = ast.parse(expression, mode="eval").body
        if not isinstance(tree, ast.BinOp) or type(tree.op) not in _OPS:
            raise ValueError("only addition and multiplication are supported")
        if not all(
            isinstance(node, ast.Constant) and type(node.value) is int
            for node in (tree.left, tree.right)
        ):
            raise ValueError("operands must be integers")
        return Result.ok(
            {"result": _OPS[type(tree.op)](tree.left.value, tree.right.value)}
        )
    except (SyntaxError, ValueError, TypeError, OverflowError) as error:
        return Result.err({"errorType": "VALIDATION_ERROR", "message": str(error)})


assert calculate("6 * 7").unwrap() == {"result": 42}
assert calculate("True + 2").is_err()
assert calculate("1+" + "2" * 126).is_ok()
assert calculate("1+" + "2" * 127).is_err()

agent = AutonomousAgent(
    Config(agent_id="math-agent", broker_url="memory://local"),
    AutonomousConfig(
        llm=LLMConfig(
            provider="openai",
            model="gpt-4o-mini",
            api_key=os.environ["OPENAI_API_KEY"],
        ),
        max_reasoning_steps=8,
        max_total_tokens=8_000,
    ),
)
agent.register_tool(
    Tool(
        name="calculator",
        description="Calculate a small integer expression.",
        parameters={
            "type": "object",
            "properties": {"expression": {"type": "string", "maxLength": 128}},
            "required": ["expression"],
        },
        handler=calculate,
    )
)
```

### Multi-agent orchestration

Teams are explicit objects. A supervisor can decompose a goal while specialist
agents execute bounded work; the orchestrator returns typed per-member results
and preserves the host's control over model credentials and side effects.

```python
import os

from maple import AutonomousAgent, AutonomousConfig, Config, LLMConfig
from maple.autonomy.orchestrator import AgentOrchestrator, TeamMember

llm = LLMConfig(
    provider="openai",
    model="gpt-4o-mini",
    api_key=os.environ["OPENAI_API_KEY"],
)
supervisor = AutonomousAgent(
    Config(agent_id="supervisor", broker_url="memory://local"),
    AutonomousConfig(llm=llm, max_reasoning_steps=6),
)
researcher = AutonomousAgent(
    Config(agent_id="researcher", broker_url="memory://local"),
    AutonomousConfig(llm=llm, max_reasoning_steps=6),
)
orchestrator = AgentOrchestrator(max_parallel_agents=2)
team_id = orchestrator.form_team(
    "review-team",
    [
        TeamMember(supervisor, role="supervisor", capabilities=["planning"]),
        TeamMember(researcher, role="worker", capabilities=["research"]),
    ],
).unwrap()
print(team_id)
```

The example constructs a team without making a provider request. Calling `execute_supervised` can send inputs to a model provider and incur charges.

### Secure links, state, and pub/sub

A link handshake needs a live peer that answers the challenge. Before enabling `require_links`, provision the trust policy on both ends. This offline example verifies that a missing security configuration returns a typed error. It also exercises a separate local store. For cross-host notifications, follow the [secure routing guide](secure-routing.md).

```python
from maple import Agent, Config
from maple.state import ConsistencyLevel, StateStore

agent = Agent(Config(agent_id="local", broker_url="memory://policy"))
result = agent.establish_link("specialist")
assert result.is_err()
assert result.unwrap_err()["errorType"] == "NO_SECURITY_CONFIG"

state = StateStore(consistency=ConsistencyLevel.STRONG)
state.set("mission_status", {"phase": "active"}).unwrap()
print(state.get("mission_status").unwrap())
```

The link handshake is a protocol boundary, not a replacement for TLS or host
identity management. Hosts remain responsible for secret rotation, trust roots,
network exposure, and authorization policy.

### Explicit authentication configuration

JWT support is intentionally fail-closed. MAPLE never invents a signing key:
the host must provide a secret through a secret manager or environment
variable, and the secret must contain at least 32 UTF-8 bytes. A missing or
short secret returns a typed `JWT_SECRET_NOT_CONFIGURED` result.

```python
import os

from maple.security import AuthenticationConfig, AuthenticationManager

auth = AuthenticationManager(
    AuthenticationConfig(jwt_secret=os.environ["MAPLE_JWT_SECRET"])
)
issued = auth.generate_jwt(
    principal="worker-agent",
    permissions=["tasks:read", "tasks:write"],
    expires_in=3_600,
)
if issued.is_ok():
    verified = auth.verify_token(issued.unwrap())
    print(verified.unwrap().principal)
```

The configuration object keeps policy visible at the call site. Hosts should
rotate secrets outside the process, avoid logging tokens, and treat revocation
as a deny decision: a revoked token cannot be authenticated again.

### Typed failures and resource budgets

MAPLE uses `Result[T, E]` at important boundaries. A caller can compose work
without turning expected validation, capacity, or transport failures into
unstructured exceptions. Resource requests carry the budget alongside the
message so the receiving host can accept, reject, or negotiate it.

```python
from maple import Message, Priority, Result
from maple.resources import ResourceRange, ResourceRequest, TimeConstraint

request = ResourceRequest(
    compute=ResourceRange(min=2, preferred=4, max=8),
    memory=ResourceRange(min="2GB", preferred="4GB", max="8GB"),
    time=TimeConstraint(timeout="120s"),
    priority="HIGH",
)

message = Message(
    message_type="INDEX_DOCUMENTS",
    receiver="retrieval-worker",
    priority=Priority.HIGH,
    payload={"document_id": "doc-42", "resources": request.to_dict()},
)

def accept(result: Result) -> str:
    if result.is_err():
        return f"rejected: {result.unwrap_err()}"
    return f"accepted: {result.unwrap()}"
```

### Durable local queues and workflows

Use the in-memory queue while shaping a system, then move to
`FileTaskQueue` or a host-owned remote control plane when restart behavior is
part of the deployment contract. Queue transitions are ownership-checked and
bounded; restart recovery is explicitly at-least-once.

```python
from maple.task_management import TaskPriority, TaskQueue

queue = TaskQueue(max_queue_size=100)
submitted = queue.submit_task(
    "summarize",
    {"document_id": "doc-42"},
    priority=TaskPriority.HIGH,
)
task_id = submitted.unwrap()
queue.assign_task(task_id, "worker-agent").unwrap()
queue.start_task(task_id, "worker-agent").unwrap()
queue.complete_task(task_id, "worker-agent", {"status": "done"}).unwrap()
```

For stateful branches, a `Workflow` gives each node a read-only context and
commits bounded JSON state at node boundaries. The same model supports
conditional routing, bounded fan-out/fan-in, retry policies, checkpoint
stores, and explicit resume.

```python
from maple import Workflow

workflow = Workflow("normalize-document")
workflow.add_node(
    "normalize",
    lambda context: {"text": context.state["text"].strip().lower()},
).unwrap()
workflow.set_entry_point("normalize").unwrap()
workflow.add_edge("normalize", None).unwrap()

run = workflow.run({"text": "  Hello MAPLE  "}).unwrap()
assert run.status == "completed"
```

### Memory, retrieval, and citations

Run `python -m tools.retrieval_lifecycle` from a POSIX checkout to [verify persistent retrieval](retrieval-lifecycle.md) with synthetic documents. The trial checks tenant and workspace boundaries, reader revocation, expiry, deletion and recovery from a pinned snapshot.

Working memory is bounded admission, not an unbounded transcript. Retrieval
keeps source references attached to results so an application can decide how
to cite or display them. Embedding generation and corpus authorization remain
host-owned.

```python
from maple import Document, InMemoryLexicalRetriever, SourceRef
from maple.autonomy import WorkingMemory

memory = WorkingMemory(max_tokens=2_048)
memory.add("mission", "The worker is indexing the approved corpus.")

retriever = InMemoryLexicalRetriever()
retriever.add_document(
    Document(
        document_id="doc-42",
        text="MAPLE keeps source references with retrieval results.",
        source=SourceRef(uri="https://example.test/doc-42", title="MAPLE note"),
    )
).unwrap()
hits = retriever.search("source references", top_k=3).unwrap()
print(hits[0].chunk.source.uri)
```

For restartable local search, replace the in-memory retriever with
`FileLexicalRetriever` or `FileVectorRetriever`. Both use bounded versioned
JSON, atomic replacement, and local fencing. A vector retriever accepts
caller-supplied embeddings; it does not call a model or a managed vector
service on your behalf.

### Sessions, events, and code blocks

Conversation sessions store JSON-safe turns with optimistic versions and
data-only forking. Event streams retain a bounded, redacted window and expose
cursor-based reads. Code-block extraction creates content-addressed artifacts;
it never executes model-produced Python, shell, browser, or computer-use code.

```python
from maple import EventStream, InMemorySessionStore, SessionMessage

sessions = InMemorySessionStore()
session = sessions.create("case-42").unwrap()
session = sessions.append(
    session.session_id,
    SessionMessage(role="user", content="Summarize the approved report."),
    expected_version=session.version,
).unwrap()

events = EventStream(max_events=100)
events.publish(
    "session.message.accepted",
    {"session_id": session.session_id, "status": "stored"},
    run_id="run-42",
).unwrap()
batch = events.read(limit=10).unwrap()
print(batch.events[0].event_type)
```

The durable variants (`FileSessionStore`, `FileEventJournal`, and the local
run/checkpoint stores) are suitable for one host or a shared local filesystem.
They do not claim distributed consensus, exactly-once external effects, or
automatic background scheduling.

### Code blocks remain data

```python
from maple.autonomy import InMemoryArtifactStore, extract_code_blocks, materialize_code_block

model_text = "```python\nprint('stored as data')\n```"
blocks = extract_code_blocks(model_text).unwrap()
store = InMemoryArtifactStore()
for block in blocks:
    artifact = materialize_code_block(store, block).unwrap()
    print(artifact.artifact_id, artifact.size)
```

The artifact boundary validates sizes, names, UTF-8 bytes, and SHA-256
identity. It does not run Python, shell, browser, or computer-use code.

## Operational boundaries

The host configures identity, deployment and recovery for each runtime.

| Host responsibility | MAPLE contribution |
| --- | --- |
| Secret storage and rotation | Explicit authentication configuration and token lifecycle |
| Model credentials and provider choice | Provider interfaces, capability checks, and typed failures |
| Authorization policy and tenancy | Scoped local control-plane routes and host policy hooks |
| External side effects | Approval, bounded tools, cancellation signals, and durable records |
| Deployment, TLS, and network exposure | Bounded local listeners and optional certificate-bound enterprise access |
| Distributed coordination | Local file fencing, version checks and optional PostgreSQL leases and receipts |
| Untrusted-code isolation | Trusted host handlers only; MAPLE is not a sandbox |

Keeping this boundary visible is part of using MAPLE correctly. Local
durability is useful without pretending to be a hosted service, and an adapter
is useful without silently changing who owns identity or side effects.

### Configuration is honored or refused

Two rules follow from the same principle — a configuration MAPLE cannot
honor is reported, never quietly substituted
([ADR-157](adr/157-broker-configuration-fidelity-and-fail-closed-transport.md)):

- A `nats://` or `s2://` `broker_url` whose driver is not installed raises
  `BrokerUnavailableError` at agent construction. It does not fall back to the
  in-memory broker, because an agent that reports successful sends into a
  process-local bus is worse than one that fails to start.
- `require_links=True` is enforced. If the broker cannot build a link manager,
  link-enforced sends raise `SecurityError` rather than proceeding
  unenforced — a security control that cannot run refuses.

`import maple` has no global side effects; it does not construct an agent or a
broker.

## n8n companion integration

The [TypeScript project](../n8n-integration/README.md) has Agent, Coordinator and Resource Manager definitions and three example workflows. All three node definitions reference a missing `MAPLEClient` module. The [workflow review](../n8n-integration/docs/README-DETAILED.md) shows how multiple branches can reach the same external action. The guide shows how to inspect workflow JSON while that build dependency is unavailable.

## Examples and companion integrations

- [Adapter demonstrations](../demo/README.md) and their offline checks.
- [Examples](../examples/README.md) - small core and autonomy examples.
- [External demo package](../demo_package/README.md) - interactive demos; not
  included in the core wheel or sdist.
- [n8n integration](../n8n-integration/README.md) - TypeScript nodes and sample
  workflows distributed separately from Python.
- [Launch materials](../LAUNCH/README.md) - local launch/demo helpers and their
  publication boundary.

## Testing and quality

The [engineering checks](engineering-gates.md) cover CI, security, installed applications, human review scenarios and PostgreSQL rollback. Run the relevant checks from the repository root with development dependencies installed.

```bash
python -m pytest tests/ -q
python -m pytest tests/security/ -q
python -m pytest tests/autonomy/ -q
python -m pytest tests/task_management/ -q
python -m pytest tests/broker/ -q
python -m pytest tests/ --cov=maple --cov-report=term-missing
python -m black --check maple
python -m isort --check-only maple
python -m flake8 maple/ --max-line-length=88
python -m compileall -q maple
python -m maple.cli doctor --json
```

**The full suite is the release gate.** Focused suites are useful while
iterating on a boundary, but nothing ships on a subset.

The offline doctor (`python -m maple.cli doctor --json`) checks core,
evaluation, events, execution, interop, retrieval, server, and session
readiness without making a network request.

QA and review records live under [docs/qa/](qa/) and
[docs/reviews/](reviews/); architecture decisions under
[docs/adr/](adr/).
