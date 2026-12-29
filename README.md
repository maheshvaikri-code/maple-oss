<div align="center">
  <img alt="MAPLE logo" src="https://github.com/user-attachments/assets/e9eaf167-712f-448c-adf3-d55a0562cff7" />
</div>

# MAPLE - Multi Agent Protocol Language Engine

[![Version](https://img.shields.io/badge/version-2.2.0-brightgreen)](VERSION)
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-blue)](pyproject.toml)
[![TypeScript for MAPLE Web](https://img.shields.io/badge/TypeScript-Web-3178C6?logo=typescript)](apps/maple-web/src/)
[![JavaScript for Graph Designer](https://img.shields.io/badge/JavaScript-Designer-F7DF1E?logo=javascript)](maple/designer/static/canvas.js)
[![SQL for PostgreSQL](https://img.shields.io/badge/SQL-PostgreSQL-4169E1?logo=postgresql)](maple/durable/schema.sql)
[![HTML for Graph Designer](https://img.shields.io/badge/HTML-Designer-E34F26?logo=html5)](maple/designer/static/index.html)
[![CSS for Graph Designer](https://img.shields.io/badge/CSS-Designer-663399?logo=css)](maple/designer/static/style.css)

[![CI](https://github.com/maheshvaikri-code/maple-oss/actions/workflows/ci.yml/badge.svg)](https://github.com/maheshvaikri-code/maple-oss/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Documentation](https://img.shields.io/badge/Docs-mapleagent.org-blue)](https://mapleagent.org)

MAPLE is a Python runtime for agents that exchange typed messages, call tools and carry work across process restarts. Run two agents in memory, connect separate hosts through NATS, or put recoverable jobs in PostgreSQL. The [Bot](apps/maple-bot/README.md) and [Web](apps/maple-web/README.md) applications are separate entry points.

**Quick-start languages**

[![English](https://img.shields.io/badge/English-175C51)](#installation)
[![Español](https://img.shields.io/badge/Espa%C3%B1ol-175C51)](docs/quickstart/es.md)
[![Français](https://img.shields.io/badge/Fran%C3%A7ais-175C51)](docs/quickstart/fr.md)
[![Deutsch](https://img.shields.io/badge/Deutsch-175C51)](docs/quickstart/de.md)
[![Português](https://img.shields.io/badge/Portugu%C3%AAs-175C51)](docs/quickstart/pt-BR.md)
[![हिन्दी](https://img.shields.io/badge/%E0%A4%B9%E0%A4%BF%E0%A4%A8%E0%A5%8D%E0%A4%A6%E0%A5%80-175C51)](docs/quickstart/hi.md)
[![தமிழ்](https://img.shields.io/badge/%E0%AE%A4%E0%AE%AE%E0%AE%BF%E0%AE%B4%E0%AF%8D-175C51)](docs/quickstart/ta.md)
[![简体中文](https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-175C51)](docs/quickstart/zh-Hans.md)
[![日本語](https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-175C51)](docs/quickstart/ja.md)
[![한국어](https://img.shields.io/badge/%ED%95%9C%EA%B5%AD%EC%96%B4-175C51)](docs/quickstart/ko.md)
[![العربية](https://img.shields.io/badge/%D8%A7%D9%84%D8%B9%D8%B1%D8%A8%D9%8A%D8%A9-175C51)](docs/quickstart/ar.md)

[Quick start](#quick-start) · [Features and capabilities](#features-and-capabilities) · [Architecture](#architecture) · [Core recipes](#core-recipes) · [Management Studio](#management-studio) · [Recovery drills](#scheduling-and-recovery) · [Changelog](CHANGELOG.md)

**Choose a build.** [VERSION](VERSION) records the 2.2.0 release baseline. The feature guide below describes the **development checkout**, including separate applications and private operator tools. Use the source tree for these examples and record `git rev-parse HEAD` with the package version. Check the [release notes](#release-status) before relying on a feature in a published package.

## Installation

For the published Core package, install `python -m pip install maple-oss` in a virtual environment. For this branch, start at the repository root. Python 3.12 is a convenient common interpreter. The [Core metadata](pyproject.toml) declares Python 3.8+, the [CI matrix](.github/workflows/ci.yml) covers 3.10–3.12, and the durable driver requires 3.11+.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m maple.cli doctor --json
```

On Windows activate with `.venv\Scripts\Activate.ps1`. The doctor runs offline. Look for `"ready": true`. It checks local capabilities, without probing a broker, database or model provider.

| To run | Add to the checkout | First exercise |
|---|---|---|
| Core or Harness | Base install | [Exchange a message](#quick-start) or [test tool decisions](docs/harness.md) |
| Live agents across hosts | `python -m pip install -e '.[nats]'` and a NATS server | [Echo request](#try-a-worker-and-requester) |
| Recoverable workers | `python -m pip install -e '.[durable]'` and a disposable PostgreSQL 17 instance | [Crash and recover](docs/durable-runtime.md) |
| Model-backed agents | [Provider extras](pyproject.toml) such as `.[llm]` and host credentials | [Register a calculator tool](#autonomous-agent-with-a-safe-local-tool) |
| Studio lab | Python 3.12, `.[durable,security]`, PostgreSQL 17 tools on PATH and a private, unprivileged POSIX account | [Review a policy change](#management-studio) |
| Local document lookup | `python -m pip install ./apps/maple-bot` | [Try Bot with bundled text](apps/maple-bot/README.md) |
| Browser workers | [Web setup](apps/maple-web/README.md) with its own Node dependencies | Compare offers and inspect a trace |
| Agent and model metrics | Local POSIX storage, Core and Bot for the combined demo | [Synthetic tenant](docs/observe.md) |
| Visual workflows | [Separate n8n package](n8n-integration/README.md) | Inspect a sample workflow before configuring a host |

## Quick Start

### Typed agent messaging

Run this in one Python process. The worker handles a request and returns a correlated reply. No API key, server or model is needed.

```python
from maple import Agent, Config, Message

worker = Agent(Config(agent_id="worker", broker_url="memory://demo"))
caller = Agent(Config(agent_id="caller", broker_url="memory://demo"))

@worker.handler("ECHO")
def echo(message: Message) -> Message:
    return Message("ECHO_REPLY", payload=message.payload)

received = []

@caller.handler("ECHO_REPLY")
def record_reply(message: Message) -> None:
    # The ordinary inbox also sees replies on this in-memory broker.
    received.append(message.message_id)

worker.start()
caller.start()
try:
    request = Message("ECHO", receiver="worker", payload={"text": "Hello, MAPLE!"})
    result = caller.request(request, timeout="3s")
    if result.is_ok():
        reply = result.unwrap()
        assert reply.sender == worker.agent_id and reply.message_type == "ECHO_REPLY"
        print(reply.sender, reply.payload["text"])
    else:
        print(result.unwrap_err()["errorType"])
finally:
    caller.stop()
    worker.stop()
```

Expect `worker Hello, MAPLE!`. A send can succeed before the recipient has handled the message. Use a request when you need a reply and a durable receipt when you need to retrieve a result after the caller exits.

```mermaid
sequenceDiagram
    participant C as Caller
    participant B as In-memory broker
    participant W as Worker
    C->>B: ECHO with correlation ID
    B->>W: Dispatch to registered handler
    alt Reply within deadline
        W-->>B: ECHO_REPLY
        B-->>C: Correlate reply and check sender
    else Deadline expires
        C->>C: Return TIMEOUT and reconcile before retry
    end
```

For a second offline check run `python -m maple.cli harness test`. [Harness](docs/harness.md) checks the outcome and the attempted tool sequence, including denied and over-budget cases. The simulated ticket uses no external account. Use the Python API to set the allowlist, deadlines, declared costs and expected output. With the durable extra, [rehearse worker loss](docs/harness.md#exercise-recovery) or [inspect an existing receipt](docs/harness.md#inspect-a-real-receipt) before deciding whether to retry.

## Features and capabilities

Choose a starting point by the result you need. Each guide identifies the services and permissions you supply.

| Goal | Where to start | What to check |
|---|---|---|
| Exchange a typed message | [Core](#quick-start), [distributed agents](#running-distributed-agents-from-this-checkout), [mailbox](#mailbox-protocol) | A send, a delivery receipt and a completed task are different outcomes. |
| Give an agent tools | [Core capabilities](#capability-surface), [Connect](#maple-connect), [protocol adapters](#integrations-and-protocol-boundaries) | Select a provider, limit calls and costs, and grant only the operations the agent needs. |
| Test decisions before execution | [Harness](docs/harness.md), [Graph Designer](#local-guardrails-and-graph-workflows), [human review](#human-in-the-loop-hitl) | Check proposed actions, blocked paths and review points with synthetic data. |
| Continue after a restart | [Durable workflows](#durable-workflows), [shared state](#shared-state-and-recovery) | Save the submission key or receipt and identify which effects are safe to retry. |
| Search documents or compare offers | [Bot and Web](#browser-and-bot-workflows), [browser agent networks](#build-a-browser-agent-network) | Choose local data, pair a gateway only when needed and inspect the citations or trace. |
| Diagnose a failed run | [Observe](#observe-and-evaluation), [operations](#enterprise-operations-and-reliability), [Studio](#management-studio) | Follow the trace, check missing measurements and consult the authoritative run record. |
| Control access and capacity | [Governance](#governance-and-access), [scheduling and recovery](#scheduling-and-recovery) | Separate authors from reviewers and distinguish worker recovery from database promotion. |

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
| FileBroker | Local spool shared by processes on one host | [File transport contract](docs/adr/167-file-broker-multi-process-on-one-host.md) |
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
- A [reconnect](docs/qa/nats-reconnect.md) resumes queued sends. Permanently
  invalid messages are reported as undeliverable so later sends can proceed.
- Core NATS delivery is best effort. The bounded outbound queue can refuse
  sends and is lost on process exit. Neither a send ID nor a presence beacon
  guarantees delivery. See [ADR-171](docs/adr/171-distributed-agent-requests.md)
  and the [two-server verification guide](docs/distributed-agents.md).

## Enterprise operations and reliability

[Configure request controls](docs/enterprise-operations.md) for RunServer, Graph Designer and MAPLE Web. Wrap synchronous operations, enforce tenant budgets with SQLite or PostgreSQL, correlate failures with Observe and inspect a private incident report. Hosts opt in explicitly.

[See the tested scope](docs/qa/enterprise-operations.md) and [synthetic incident report](docs/qa/enterprise-operations.png).

The following phases belong to the enterprise engineering work in this checkout. Connect and Graph Designer have their own release histories.

| Phase | Capability | Operator check |
|---|---|---|
| 1 | [Engineering checks](docs/engineering-gates.md) | Require all four merge checks, including installed application and rollback exercises. |
| 2 | [Enterprise RunServer](docs/enterprise-identity.md) | Bind OAuth access tokens to client certificates and require an independent reviewer and audit acknowledgement. |
| 3 | [HTTP contracts](docs/request-contracts.md) | Check JSON body limits, media types and failure formats across five services. |
| 4 | [Supply chain](docs/supply-chain.md) | Scan history and packages, check advisories and [verify signed build evidence](docs/evidence-verification.md). |
| 5 | [Storage upgrades](docs/persistence.md) | Check SQLite versions, PostgreSQL migration history and rollback against the [store inventory](docs/persistence-inventory.md). |
| 6 | [Runtime resilience](docs/resilience.md) | Bound connections and request time, apply circuit breakers and retry rules, and drain listeners on shutdown. |
| 7 | [Capacity](docs/capacity.md) | Limit tenant demand and worker sessions, narrow queue polling and measure throughput across processes. [Benchmark workflows and worker recovery](docs/workflow-benchmarks.md). |
| 8 | [Disaster recovery](docs/recovery-assurance.md) | Run six synthetic scenarios with `python -m tools.recovery_assurance` in a disposable lab. Verify receipts and results after restore, failover and worker replacement. |

### Governance and access

A human approving an agent action grants permission for that action. Publishing the rules that govern future requests requires a separate policy review.

| Phase | Scope | Workflow |
|---|---|---|
| 9 | [Enterprise governance](docs/governance.md) | Evaluate roles, purpose, clearance and expiry with `ManagedPolicy`. Record decisions in a tenant SQLite journal and inspect aggregates with `control_report`. |
| 10 | [Distributed governance](docs/control-plane.md) | Coordinate policy versions and revocation through a dedicated PostgreSQL writer. Bind identities by issuer, simulate policies offline and aggregate node decisions. See [local verification](docs/qa/control-plane.md). |
| 11 | [Governance operations](docs/governance-ops.md) | Compare a draft with the active policy in the terminal, submit an immutable proposal, obtain a separate review, offboard identities and monitor drift. See [three-host client measurements](docs/qa/governance-ops-site.md). |

## Management Studio

[**Rehearse a workflow review**](docs/studio-pilot.md) with separate author and reviewer sessions. Filter proposals by decision, check offline execution and reconcile receipts after a lost response.

[**Operational checks**](docs/enterprise-verification.md) verify Studio session revocation, a cold PostgreSQL restore, concurrent workflow results and installed Core execution in Docker and local Kubernetes.

[**Enterprise qualification**](docs/enterprise-30-45.md) covers local adoption checks and optional redacted review receipts. Studio keeps workflow execution in the disposable lab. Run `python -m tools.enterprise_qualification` from a development checkout for [three repeatability checks in fresh interpreters](docs/enterprise-30-45.md#repeatability-gate). The aggregate report keeps release approval separate.

[**Studio 29**](docs/studio-29.md) connects workflow incidents with task generations, assigned agents, configured nodes and evaluation evidence. Explore historical quality, latency, token and cost trends. Check extension ownership, declared permissions and exact release approvals. The separate `python -m tests.studio_lab --submissions` exercise supports human review and synthetic offline execution. [Trends preview](docs/qa/studio-29-trends.png) · [Incidents preview](docs/qa/studio-29-incidents.png)

[**Studio 28**](docs/studio-governance.md) brings run timelines, skill and plugin inspection, hook checks, distributed connector status, conditional routing and parallel joins to Management Studio. Authors can export workflow proposals for review. Real installations remain read-only for connector administration. [Routes preview](docs/qa/studio-28-routes.png) · [Distributed preview](docs/qa/studio-28-distributed.png)

Try [**Studio 27**](docs/studio-evidence.md) with `python -m tests.studio_lab --workbench`. Compare adjacent Observe windows, inspect a bound Connect manager, review two-worker evaluation receipts and build an ordered graph for validation and JSON export. [Comparison preview](docs/qa/studio-27-comparison.png) · [Builder preview](docs/qa/studio-27-builder.png)

Open [**Workbench**](docs/studio-workbench.md) for paged run history, workflow review, Evals and Observe, Connect, MAPLE Web report inspection, mailbox validation and recovery evidence. Authors can validate graphs, run Harness scenarios, evaluate synthetic output and tool order, and try an installed Bot against its sample corpus. Launch `python -m tests.studio_lab --workflow-review` for the isolated approval exercise. Workflow approval requires its own lab credential. Production workflow writes and uncertain effects stay blocked.

[Enterprise capability inventory](docs/studio-capabilities.md) · [Light preview](docs/qa/studio-capabilities-light.png) · [Dark preview](docs/qa/studio-capabilities-dark.png)

Use **Capabilities** to find a workspace view or identify a separate tool. Search **Agents** by ID or skill and choose **Assigned runs** to investigate recent tasks. In **Workflows**, filter by state, run ID, workflow, task or agent. Searches cover up to 100 registrations and 50 recent runs. **Switch theme** is available at sign-in and in the header.

[Management Studio](docs/management-studio.md) is an internal browser console for one tenant and workspace per operator process. Use synthetic records and a private terminal. Run `python -m tests.studio_lab` with the [lab prerequisites](#installation). Choose one of the optional modes below when starting a fresh lab.

1. Open the author session. Inspect registered agents, workflow stages and aggregate decisions. Draft a policy change and compare it with the current version.
2. Open a separate reviewer session. Review the exact proposal and approve or reject it. A directory administrator manages identities separately from policy publication.
3. In the native lab, open **Operations → Errors only** as author. Follow a failed tool call to its parent spans. Check sample coverage in **Control Center** before comparing clusters.

| Phase | Lab or view | Capabilities |
|---|---|---|
| 12 | [Default lab](docs/management-studio.md) | Developer session keys, two-person policy publication and redacted node totals. |
| 13 | [Sign-in](docs/studio-identity.md) · `--local` | Try password and authenticator sign-in. A separately configured OIDC provider can assert MFA. Sessions expire and can be revoked. |
| 14 | [Directory](docs/studio-directory.md) · `--directory` | Manage organizations, teams, users, roles, sessions and security history on one host. The optional SCIM Users and Groups subset provisions identities. |
| 15 | [Shared identity](docs/studio-hardening.md) · `--shared` | Coordinate access reviews and revocation through PostgreSQL, require independent grant approval and exercise retention and witnessed recovery. |
| 16 | [Native directory](docs/studio-resilience.md) · `--native` | Try five profiles in a fresh relational database. Revoke administrators, issue temporary emergency access, export audit records, rotate keys and rehearse recovery. |
| 17 | [Operations](docs/studio-operations.md) | Inspect leases, runs, policy counts, source outages, optional Observe traces, usage and capacity. This view tracks incidents within the Studio process. |
| 18 | [Control Center](docs/studio-control.md) | Compare reporting availability, error budgets and cost across up to eight clusters. Retain incident history in SQLite and export a JSON outbox. Two operators can pause warning reminders. Critical alerts stay active. |
| 19 | [Distributed operations](docs/studio-distributed.md) | Collect aggregate reports outside the browser with `tools.studio_fleet`, queue private HTTPS webhook and chat deliveries, review retries and restore a witnessed journal. The synthetic lab uses private receivers. |

[Light preview](docs/qa/studio-light.png) · [Dark preview](docs/qa/studio-dark.png) · [Browser verification](docs/qa/management-studio.md) · [Design workflow](DESIGN.md)

## Scheduling and recovery

These checkout tools exercise repeatable arithmetic on approved capacity. Use a trusted private lab. The individual batch scheduler and the resident pool have separate queues and pause controls.

| Phase | Choose this mode for | Execution and recovery |
|---|---|---|
| 20 | [Local orchestration](docs/studio-orchestration.md) | Try skill matching, tenant quotas, placement, drain, quarantine and takeover with SQLite and a child process per task. Host labels simulate placement. |
| 21 | [One distributed batch](docs/studio-scheduler.md) | Reserve work in PostgreSQL, check authority before launch and dispatch through MAPLE agents with optional pinned SSH workers. Two operators control admission. Run `python -m tools.studio_scheduler_drill` for the disposable replication drill. |
| 22 | [Resident pools](docs/studio-lifecycle.md) | Submit successive batches to reusable workers. A standby can reclaim abandoned work after lease expiry. Studio records reviewed pause, resume, credential rotation and revocation decisions. See [site results and limits](docs/qa/studio-lifecycle-site.md). |
| 23 | [Resident pool recovery](docs/studio-recovery.md) | Use `python -m tools.studio_recovery_drill` to exercise gateway loss, writer loss and combined failure with disposable PostgreSQL 17. Check recovery against the same verified source revision. |
| 24 | [Multi-site resilience](docs/studio-multisite.md) | Run `python -m tools.studio_multisite_drill` to rehearse two supervised PostgreSQL handoffs locally. Verify standby replay, old writer shutdown, credential continuity and rejection of stale results. [One supervised three-host trial](docs/qa/studio-multisite.md#final-three-host-handoff) recovered 12 resident jobs with one retry and reconciled three durable workflows. |
| 25 | [Capability finder](docs/studio-capabilities.md) | Find workspace tools, inspect active registrations and filter assigned runs. |
| 26 | [Workbench](docs/studio-workbench.md) | Investigate durable queues, review isolated lab approvals, inspect Observe, test graphs and evaluations, search Connect contracts and verify supplied evidence. |
| 27 | [Comparison, Campaign, Installed and Builder](docs/studio-evidence.md) | Compare scores and usage, verify replay counts and revisions, inspect read-only installation state and create linear workflow drafts. |
| 28 | [Timeline, Extensions, Distributed and Routes](docs/studio-governance.md) | Correlate execution and evaluation records, inspect host bindings, rehearse synthetic connector changes and prepare scoped review proposals. |
| 29 | [Incidents, Trends, extension governance and human review](docs/studio-29.md) | Investigate recovery options, compare historical coverage, check approved plugin versions and rehearse independently approved synthetic workflows. |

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

The [source archive tool](tools/studio_artifact.py) builds a tar archive from a full Git revision. Verify the revision and independently supplied SHA-256 digest before running the extracted checkout. The drill runs fixed tasks with resource limits and keeps database credentials out of the worker processes.

Read the three JSON reports separately. Each scenario should finish 12 jobs across two batches. Expect one retry for gateway loss and combined loss. With writer loss alone, the gateway retains the verified reply and settles it without repeating the calculation. This isolated exercise cannot establish production failover, multi-tenant isolation or sustained availability.

## Local guardrails and graph workflows

[Convert a portable workflow](docs/workflow-interop.md) into Core and Web SDK definitions with `python -m tools.workflow_migrate`. Compare chains and parallel branches using the fixed offline parity tests.

Start with a [stage policy](docs/guardrails-foundation.md) to classify a proposed action as allowed, denied or subject to approval. Enable enforcement in the agent or workflow that executes it.

[Rehearse an upgrade and rollback](docs/graph-qualification.md) on an isolated PostgreSQL cluster. The [Phase 8 report](docs/qa/graph-qualification.md) covers competing workers, legacy receipts, installed-package checks and keyboard access.

[Open MAPLE Graph Designer](docs/graph-designer.md) with `python -m maple.designer`. Edit typed routes, attach stage policies, compare immutable versions and inspect synthetic runs from a local browser. Separate editor and auditor links expire when the server stops.

![Graph Designer showing an invoice workflow and payment guardrails](docs/qa/graph-designer.png)

[Run a guarded invoice example](docs/local-guardrails.md) with typed JSON graphs, conditional routes, parallel checks and single-use local review. Agent policies can block model, tool, memory and handoff operations. These opt-in features run on one host. The static distributed compiler rejects local guards.

[Simulate guarded workflows](docs/guardrail-integrations.md) with synthetic routes and injected faults. Correlate decisions, PostgreSQL transitions and model costs in Observe. Enforce policy on Connect calls and expose approved operations as agent tools or graph nodes.

## Durable workflows

[Guarded graph workflows](docs/distributed-guardrails.md) now have a separate private PostgreSQL backend. Registered workers can hand off committed steps, consume a time-limited approval in another process and stop uncertain external effects for reconciliation. Parallel branches share one worker. See the [independent qualification](docs/qa/distributed-guardrails-independent.md).

Choose a [durable exchange](docs/durable-exchange.md) for one request and reply that must survive a disconnect. Choose a [durable workflow](docs/durable-runtime.md) for multiple steps, independent approval or a recoverable external action. Both use PostgreSQL. NATS is optional.

In the [ticket exercise](docs/durable-runtime.md#submit-approve-crash-and-recover), the client submits once and keeps the run ID. A separate login approves the inspected revision. The first worker exits after the example ticket service commits. A replacement can retry because the service remembers the effect key.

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

Two calls can produce one update when the provider honors the key. If the provider cannot deduplicate an uncertain effect, [reconcile the outcome](docs/reconcile.md) before issuing more work.

| Operator task | Implemented path | Boundary |
|---|---|---|
| Find workers and route notices | [Registry and directed routing](docs/secure-routing.md), [secure NATS](docs/secure-nats.md) | Keep identities, grants and subjects aligned. Live notices can be lost |
| Keep capacity available | [Persistent agent pools](docs/agent-pools.md) | 1–32 slots per process with registration and claim renewal. Handler memory stays in that process |
| Define work | [Static graphs](docs/durable-graph.md), [conditional steps](docs/conditional-workflows.md), [resumable streams](docs/resumable-streams.md) | Install trusted handlers locally. A request cannot ship executable code |
| Bound and inspect traffic | [Pending mail quotas](docs/exchange-quota.md), [evaluation scheduling](docs/durable-evaluation.md), [cross-agent traces](docs/distributed-monitoring.md) | Evaluation workers execute a fixed roster of synthetic cases |
| Audit and recover | [Audit archive](docs/audit-archive.md), [independent custody](docs/independent-custody.md), [restore evidence](docs/enterprise-reconciliation.md) | Check external receipts and effects before resuming dispatch |
| Maintain a fleet | [Credential rotation](docs/fleet-rotation.md), [worker rollback](docs/rollback-rehearsal.md), [failover drill](docs/automatic-failover.md) | A disposable lab handoff requires exclusion of the old writer. Production promotion remains an operator decision |

### Shared state and recovery

[State durability](docs/state-durability.md) depends on the records each component commits. A replacement worker still needs compatible handlers and permissions. The [continuity APIs](docs/state-continuity.md) commit separately.

1. Grant trusted participants access to a [coordination workspace](docs/coordination.md). Use [SharedContext](docs/shared-context.md) to resume turns and facts with stable identifiers and version checks. Workspace participants can read each other's checkpoints.
2. For a planned handoff, provision a [successor](docs/succession.md) and remove the original coordination grant. A timeout alone leaves ownership unchanged.
3. Before restoring service, check [standby readiness and retention](docs/durable-readiness.md), compare [restore evidence](docs/restore-evidence.md) with an independent reference and verify the [administrative audit archive](docs/audit.md). These checks are advisory.
4. For a separate synthetic site trial, start with the [qualification kit](docs/site-qualification.md) and [offline preflight](docs/site-preflight.md). Exercise a [two-login exchange](docs/site-exchange.md), a [distributed workflow](docs/site-workflow.md) or [identity rotation during promotion](docs/identity-drill.md) in an isolated lab.

## Mailbox protocol

[AgentInbox and WorkBox interoperability](docs/mailbox.md) uses the optional `maple.mailbox/0.1` profile. People type `research#aroora.ai`. On the wire, sender and recipient are structured objects. The revision 3 adapter alone translates legacy `research||aroora.ai` addresses. The profile leaves both applications unchanged.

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

The host must authenticate explicitly configured peers and store receipts before acknowledging. An ACK confirms delivery only. At-least-once delivery requires duplicate suppression. Keep the complete compact JSON context within **64 KiB**, including reference descriptors. See [conformance checks](docs/qa/mailbox.md) and [legacy tests](docs/qa/mailbox-legacy.md).

## Observe and evaluation

Use [Observe](docs/observe.md) to compare agent, workflow, tool and model events by trace and reporting window. Inspect outcome and evaluation scores alongside latency, retries, token usage and cost. A missing usage count or unknown rate stays unknown. The priced subtotal covers only priced events. Keep prompts and customer content out of identifiers.

[**AI spending and release controls**](docs/observe-ai-controls.md) reserve cost before dispatch, retain unresolved usage across restarts and compare signed evaluation exports case by case. Try the two-process rehearsal with `python -m tools.observe_ai_trial`.

1. **Collect** with opt-in [Bot recording](apps/maple-bot/README.md), [browser history](apps/maple-web/README.md#inspect-browser-runs-with-maple-observe) or [Core events](docs/observe.md). Use offline HTML, JSON or Prometheus output for local review.
2. **Compare** adjacent windows in the [tenant console](apps/maple-web/ENTERPRISE.md). Check the sample count and missing measurements before interpreting a regression.
3. **Investigate** reliability, quality and billing incidents with [responder grants](apps/maple-web/OPERATIONS.md). Keep one collector authoritative for incident transitions.
4. **Recover** interrupted delivery with the [replicated outbox](apps/maple-web/RESILIENCE.md). It holds up to 10,000 pending events. A scheduled or manual drain advances each destination independently.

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

**What the trial proved.** In the [25 December three-host exercise](docs/qa/observe-resilience.md) the Mac sent six events to both Linux collectors. With the aroora listener stopped, the KVM accepted twelve more. After restart, repair and a duplicate replay, both ledgers matched all **18 events**, with **zero pending**. This tests listener recovery. It does not establish host failover, automatic read switching or sustained throughput.

The [identity exchange and incident webhook](apps/maple-web/RESILIENCE.md) use an operator-configured provider and receiver. Exchange can issue a viewer or responder grant for up to five minutes. Forwarding defaults to preview. Tests used provider doubles. Live integrations and a 24-hour soak remain unqualified.

## Build a browser agent network

The [private HTTPS policy desk](apps/maple-web/NETWORKS.md#private-https-policy-desk) runs three local sites in a disposable Chrome profile. Review a schema-defined form, verify a signed category, approve a real read-only MCP lookup and optionally stream a local Qwen 8B draft. Qualify a signed site copy before use. No customer or partner systems are involved.

The [Web Networks guide](apps/maple-web/NETWORKS.md) walks through creating, validating, signing and serving a static support desk. A JSON graph selects trusted handlers. Independent nodes run in parallel, dependent steps receive the completed inputs and the operator can download a redacted Observe trace. The desk uses a local classifier and deterministic draft. The separate SDK supports bounded model decisions, approved MCP reads and peer receipts through host-supplied transports.

## Browser and Bot workflows

The [Bot CLI](apps/maple-bot/README.md) searches selected local files, cites source lines and reports a miss when it finds no passage. Ask a single question, use an interactive session or pipe UTF-8 lines into the command. Recording to Observe is optional.

The [Web workspace](apps/maple-web/README.md) runs multiple trusted browser workers and can display an advisory result without a server-side agent. The browser SDK also supports [numeric jobs and ticket classification](apps/maple-web/PLATFORM.md) with WebGPU or WebAssembly.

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

The [extension](apps/maple-web/README.md#change-the-limits-once) can read structured offers on the exact local demo after a user gesture. Its single edit requires preview and confirmation within 30 seconds. It changes budget and delivery limits, reruns comparison and returns a redacted receipt. It cannot place orders or control external sites.

## Capability surface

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

For the opt-in [enterprise RunServer](docs/enterprise-identity.md), each access token must match the client certificate. The host checks tenant, subject, client, scope and route. An assigned reviewer must be independent of the submitter and executor. Review admission requires a host audit acknowledgement.

An agent can use `request_human_input` to ask for missing information. With a human input store configured, the [agent API](maple/autonomy/agent.py) accepts a schema-validated answer through `respond_human_input` or a rejection through `reject_human_input`. See the [interaction tests](tests/autonomy/test_interactions.py) for follow-up rounds and restart behavior. [Tool approval records](maple/autonomy/approval.py) track permission to perform an action separately from answers to questions.

A workflow with an approval rule can pause **before** a sensitive operation. The host shows the proposed action to an authenticated reviewer. Execution resumes only with a valid grant for that request.

- [Local invoice example](docs/local-guardrails.md#a-payment-that-waits-for-review) pauses at `node.enter` before payment. The host calls `gate.approve` and then `flow.resume`. Local grants expire and must be renewed after restart.
- [Distributed review](docs/distributed-guardrails.md) stores the checkpoint in PostgreSQL. The approver must differ from the submitter and the consuming worker. An expired grant or lost reviewer permission triggers another review.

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

MAPLE fails closed for surfaces that are not native local runtime features.
Optional integrations such as Redis state operations, mutual-TLS
authentication, and OAuth2 currently return typed `NOT_IMPLEMENTED` results
where they are not configured. JWT, API-key, and certificate paths remain
separate local mechanisms. `TrustedLocalExecutor` accepts explicitly trusted
host handlers; it is not an untrusted-code sandbox.

### Resource and reliability primitives

`ResourceManager` distinguishes renewable capacity from consumable budgets.
`LeaseManager` and `FileLeaseManager` provide bounded holds with fencing tokens;
expiry is the recovery mechanism when a local holder crashes. `TaskQueue` and
`FileTaskQueue` preserve ownership checks and explicit at-least-once restart
semantics. Nothing in these local primitives silently upgrades an external
side effect to exactly once.

## MAPLE Connect

Run `python -m tools.connect_qualification` from a trusted POSIX checkout for [nine offline lookup checks](docs/connect-qualification.md) across CSV, JSON and SQLite.

[MAPLE Connect](docs/connect.md) lets a host grant specific operations to a tenant and actor. Search all **195 built-in operations** offline with `python -m maple.connect inventory`. The catalog lists contracts. A live call also needs a configured handler, grants, any required approval and access to the target resource.

| Category | Operations | Scope | Offline command |
|---|---:|---|---|
| [Local data](docs/connect.md) | 3 | Exact ID lookups in CSV, JSON or SQLite snapshots | Use the demo below |
| [Messaging](docs/connect-phase2.md) | 17 | Approved outbound email, workplace chat, notifications, WhatsApp and Telegram to configured recipients | `python -m maple.connect messaging` |
| [Engineering](docs/connect-phase3.md) | 25 | Read status for developer and DevOps resources selected by host aliases | `python -m maple.connect devops` |
| [Data and cloud](docs/connect-phase4.md) | 50 | Inspect metadata without reading table rows or object contents | `python -m maple.connect data` |
| [Business](docs/connect-phase5.md) | 50 | Read approved CRM, ERP and finance metadata | `python -m maple.connect business` |
| [Workplace](docs/connect-phase6.md) | 50 | Check one field per productivity, collaboration, HR or IT service request | `python -m maple.connect workplace` |

Try a local inventory lookup and inspect its audit record. The demo uses synthetic data and stays offline.

```sh
work=$(mktemp -d)
python -m maple.connect init "$work/desk"
python -m maple.connect catalog "$work/desk"
python -m maple.connect call "$work/desk" inventory.lookup A1
python -m maple.connect history "$work/desk"
```

The [Python gateway](docs/adr/202-connect.md) also supports credential resolution, persistent audit and Core ToolRegistry integration. Discover allowlisted tools from a trusted loopback MCP server and approve each call separately. Dynamically discovered tools are outside the built-in count.

- **One process.** Use [connector management](docs/connect-phase7.md) for tenant grants, pauses, coordinated OAuth refresh, passive health and Observe outcomes.
- **Several workers.** Use [distributed controls](docs/connect-phase8.md) to share revocation, quotas and circuit recovery with SQLite on one host or a single PostgreSQL writer across hosts. An offline dashboard and optional Vault KV v2 resolver support administration.
- **Several regions.** The [operations preview](docs/connect-phase9.md) adds regional routing, gated failover, a role-based HTTPS console, federated access tokens, a shared audit and cost journal and a private connector release catalog. The console demos use synthetic identities and data. Database failover remains host-managed.

## Integrations and protocol boundaries

The [ten Python adapters](maple/adapters/) translate messages, tools and capabilities. The host supplies external runtimes, credentials and deployment.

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

Install optional extras from [pyproject.toml](pyproject.toml) as needed. The model examples use the `llm` extra. Authentication examples use `security`. Keep keys out of shell history and source control.

### Autonomous agent with a safe local tool

Set `OPENAI_API_KEY` through the environment for both setup examples below.
The calculator recognizes one addition or multiplication of two integer
literals. It never executes model text as Python.

```python
import ast
import operator
import os

from maple import AutonomousAgent, AutonomousConfig, Config, LLMConfig, Result, Tool

_OPS = {ast.Add: operator.add, ast.Mult: operator.mul}


def calculate(expression: str = "") -> Result:
    try:
        tree = ast.parse(expression, mode="eval").body
        if not isinstance(tree, ast.BinOp) or type(tree.op) not in _OPS:
            raise ValueError("only addition and multiplication are supported")
        if not all(
            isinstance(node, ast.Constant) and isinstance(node.value, int)
            for node in (tree.left, tree.right)
        ):
            raise ValueError("operands must be integers")
        return Result.ok(
            {"result": _OPS[type(tree.op)](tree.left.value, tree.right.value)}
        )
    except (SyntaxError, ValueError, TypeError, OverflowError) as error:
        return Result.err({"errorType": "VALIDATION_ERROR", "message": str(error)})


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
            "properties": {"expression": {"type": "string"}},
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

A link handshake needs a live peer that answers the challenge. Before enabling `require_links`, provision the trust policy on both ends. This offline example verifies that a missing security configuration returns a typed error. It also exercises a separate local store. For cross-host notifications, follow the [secure routing guide](docs/secure-routing.md).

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

Run `python -m tools.retrieval_lifecycle` from a POSIX checkout to [verify persistent retrieval](docs/retrieval-lifecycle.md) with synthetic documents. The trial checks tenant and workspace boundaries, reader revocation, expiry, deletion and recovery from a pinned snapshot.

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
([ADR-157](docs/adr/157-broker-configuration-fidelity-and-fail-closed-transport.md)):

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

The [TypeScript project](n8n-integration/README.md) has Agent, Coordinator and Resource Manager definitions and three example workflows. All three node definitions reference a missing `MAPLEClient` module. The [workflow review](n8n-integration/docs/README-DETAILED.md) shows how multiple branches can reach the same external action. The guide shows how to inspect workflow JSON while that build dependency is unavailable.

## Examples and companion integrations

- [Adapter demonstrations](demo/README.md) and their offline checks.
- [Examples](examples/README.md) - small core and autonomy examples.
- [External demo package](demo_package/README.md) - interactive demos; not
  included in the core wheel or sdist.
- [n8n integration](n8n-integration/README.md) - TypeScript nodes and sample
  workflows distributed separately from Python.
- [Launch materials](LAUNCH/README.md) - local launch/demo helpers and their
  publication boundary.

## Testing and quality

The [engineering checks](docs/engineering-gates.md) cover CI, security, installed applications, human review scenarios and PostgreSQL rollback. Run the relevant checks from the repository root with development dependencies installed.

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

QA and review records live under [docs/qa/](docs/qa/) and
[docs/reviews/](docs/reviews/); architecture decisions under
[docs/adr/](docs/adr/).

## Changes in this checkout

| Area | What changed | Evidence |
|---|---|---|
| Messaging | Bounded NATS sends, correlated requests and explicit routing policies | [Reconnect checks](docs/qa/nats-reconnect.md) |
| Durable work | PostgreSQL receipts, worker pools, static stages, approval gates and keyed effects | [Pool trial](docs/qa/three-host-pools.md) and [enterprise controls](docs/qa/enterprise-controls.md) |
| Mailbox | Structured addresses, context limits, receipts and legacy translation | [Mailbox profile](docs/mailbox.md) |
| Applications | Local citations, browser workers, offline submissions and scoped gateways | [Browser job trial](docs/qa/web-site-trial.md) |
| Observe | Agent and workflow evaluations, token costs, incident routing and independent telemetry replicas | [Resilience verification](docs/qa/observe-resilience.md) |

The [feature guide](#features-and-capabilities) also covers [Connect](#maple-connect), [guarded graphs](#local-guardrails-and-graph-workflows), [governance](#governance-and-access), [Studio](#management-studio) and [resident agent recovery](#scheduling-and-recovery).

See the [unreleased changelog](CHANGELOG.md#unreleased) for the complete development history, including Apache-2.0 adoption. Earlier distributions retain their original terms.

## Release status

| Version | State |
| --- | --- |
| **2.2.0** | **Published** on PyPI as `maple_oss-2.2.0` (2026-09-06) and tagged as a GitHub Release. |
| **2.1.0** | **Published** on PyPI as `maple_oss-2.1.0` (2026-09-02) and tagged as a GitHub Release. The release assets are byte-identical to the PyPI artifacts, verified by SHA-256, and a fresh-virtualenv install was checked before the tag was announced. |
| **2.0.0** | Published on PyPI as `maple_oss-2.0.0` (uploaded 2026-08-31) and tagged as a GitHub Release with source and wheel artifacts. |

Documentation ships with the release, not after it. Every public claim in this
README, the docs, and the website is reconciled against the tree before a tag is
cut.

**If you are on 2.0.0**, note that 2.1.0 fixes controls that silently did
nothing — a `send()` that always succeeded can now fail, and a transport that
accepted security configuration it ignored now refuses. The
[changelog](CHANGELOG.md) carries the migration notes.

The website concept is deferred. The entire local `website/` directory is ignored by Git.

## What was new in 2.1.0

2.1.0 was a correctness release. Every change closed a case where a control
silently did nothing. Kept here because the migration notes still apply to
anyone coming from 2.0.0.

| Change | Before | Now |
| --- | --- | --- |
| **Backpressure** | A "bounded" queue overflowed into an unbounded list; 25,000 sends were all accepted with 15,000 held in memory | `send()` refuses with `QUEUE_FULL` and the caller can act |
| **Undeliverable messages** | Delivered to zero handlers and discarded with no error, counter, or log | Counted in `get_statistics()`, logged once per receiver, and available through a dead-letter hook |
| **Transport security** | A `nats://` agent accepted `require_links` and enforced nothing | Construction refuses a transport that cannot honor the configured controls |
| **Broker configuration** | `import maple` pinned the broker to a throwaway config; every later `SecurityConfig` was discarded | Configuration reaches the broker; importing has no side effects |
| **Scoped runtimes** | Every `broker_url` returned the same process-wide bus, so separate tenants saw each other in discovery | `memory://tenant-a` and `memory://tenant-b` are isolated buses and registries |
| **Transport contract** | The two brokers shared no interface and had drifted six methods apart | A `Broker` protocol with a conformance suite every transport must pass |

**2.1.0 changes behavior.** These are corrections to controls that did nothing,
not new restrictions — but code that relied on the previous behavior will
notice. A `send()` that always succeeded can now fail, and agents on different
`broker_url` values no longer share a bus. See the
[changelog](CHANGELOG.md) for the migration notes.

## What is new in 2.2.0

2.2.0 continues what 2.1.0 started. 2.1.0 fixed controls that silently did
nothing; 2.2.0 fixes the same class one layer out — numbers that never left the
process, shutdowns that discarded work while returning cleanly, configuration
accepted and ignored, waits that never woke, and a transport that had never once
connected.

One item changes what MAPLE *is*: `FileBroker` makes it multi-process on one
host.

| Change | What it means |
| --- | --- |
| **Metrics leave the process** ([ADR-162](docs/adr/162-metrics-export-without-a-dependency.md)) | Thirteen components implement `get_statistics()` and none of it escaped. `maple.monitoring` renders Prometheus text using only the standard library — no new dependency. MAPLE renders; the host serves. |
| **Two clocks, and a drain on shutdown** ([ADR-163](docs/adr/163-two-clocks-and-a-drain-phase.md)) | Durations no longer ride the wall clock, so an NTP step cannot skip a circuit-breaker window or hold one open. `stop()` drains queued work to a deadline and *reports* what it could not. |
| **Configuration is validated** ([ADR-164](docs/adr/164-configuration-is-validated-at-construction.md)) | Nine invalid configurations were accepted silently. It also closed a hole in ADR-157: `NATS://` and `nats:/` fell back to the in-process broker, so a typo defeated a fail-closed guarantee. |
| **Waits end when their subject does** ([ADR-165](docs/adr/165-waits-end-when-the-thing-they-wait-for-does.md)) | A thread parked in `receive()` never woke after `stop()`. It now returns `AGENT_STOPPED`. |
| **Delivery on a signal** ([ADR-166](docs/adr/166-deliver-on-a-signal-not-a-poll.md)) | The broker's 10 ms poll cost latency on every hop — p50 4.8 ms, now 0.33 ms. |
| **`FileBroker`** ([ADR-167](docs/adr/167-file-broker-multi-process-on-one-host.md)) | **MAPLE is no longer a single-process runtime.** A file-backed transport carries messages between processes on one host, and it passes the broker conformance suite unchanged. |

## Documentation map

- [Getting started](docs/getting-started.md)
- [API reference](docs/api-reference.md)
- [Protocol specification](docs/Protocol_Language_Specification.txt)
- [Protocol comparison](docs/protocol-comparison.md)
- [Type system](docs/type-system.md)
- [Best practices](docs/best-practices.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Roadmap](docs/roadmap.md) - the consolidated backlog: what is Native,
  what is Preview and why, and what is deliberately not built
- [Framework parity ledger](docs/agent-framework-parity.md) - per-capability
  evidence behind each status
- [Changelog](CHANGELOG.md)
- [Architecture decisions](docs/adr/) include the 2.1.0
  delivery contract ([157](docs/adr/157-broker-configuration-fidelity-and-fail-closed-transport.md),
  [159](docs/adr/159-backpressure-observable-delivery-and-a-race-free-delivery-path.md)),
  scoping ([160](docs/adr/160-agent-scope-and-runtime-lifetimes.md)), and the
  broker contract ([161](docs/adr/161-broker-contract-and-the-path-to-multi-host.md))
- [2.0.0 release checklist](docs/releases/v2.0.0.md)

## Project structure

```text
maple-oss/
├── apps/                  Separate Bot and Web applications
├── maple/                 Python runtime and public package
├── docs/                  specifications, ADRs, plans, reviews, and QA records
├── tools/                 Studio, operator commands and recovery drills
├── tests/                 Python regression and contract tests
├── examples/              supported examples
├── demo/                  adapter-focused demonstrations
├── demo_package/          external interactive demo package
├── n8n-integration/       companion TypeScript integration
├── website/               historical static site handoff notes
├── pyproject.toml         package metadata and optional dependencies
├── VERSION                Python package version
└── CHANGELOG.md           release history
```

## Contributing

```bash
python -m pip install -e ".[dev,llm,security,adapters]"
python -m pytest tests/ -q
```

Keep behavior changes covered by tests, preserve local versus hosted
boundaries, and update the relevant docs, changelog, and review/QA artifact.

## License and attribution

MAPLE is available under the [Apache License 2.0](LICENSE). You can use it in open source projects, proprietary products and hosted services.
[Enterprise support](COMMERCIAL_LICENSE.md) is optional.

Created by [Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)](ATTRIBUTION.md).

- GitHub: <https://github.com/maheshvaikri-code/maple-oss>
- Issues: <https://github.com/maheshvaikri-code/maple-oss/issues>
- Documentation site: <https://mapleagent.org>
