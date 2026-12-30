# MAPLE capability audit · Phases 51–57

Baseline `24e6deba`. The question is what remains between an existing feature and the Workspace operator who needs it. This index covers every top-level Python package and application, including nested mailbox and connector families. It groups related functions. It does not certify every provider, deployment or combination of feature flags. Graphify was unavailable. The inventory comes from tracked sources, tests and historical qualification records.

**Verified** identifies a demonstrated local capability within its stated fixture. **Partial** means a working component has an integration boundary. **Qualification** identifies a working implementation whose target environment requires separate evidence. **Missing** is a gap at baseline. **Deferred** identifies a deliberate scope boundary. Linked reports retain their original revision and date.

## Component inventory

| Owner | Capability and evidence | Baseline and remaining boundary |
|---|---|---|
| [core](../maple/core/) | Typed envelopes, serialization, errors and [protocol tests](../tests/core/) | Verified for fixture formats. Optional codecs require their own dependencies. |
| [core/mailbox](../maple/core/mailbox/) | Structured addresses, trust, duplicate handling and [legacy conformance](../tests/mailbox/) | Verified in lab. AgentInbox and WorkBox applications remain separate. |
| [agent](../maple/agent/) | Handler dispatch, lifecycle and [agent tests](../tests/agent/) | Partial. Registration does not prove the handler is healthy. |
| [communication](../maple/communication/) | [Request/reply, pub/sub and streams](../tests/communication/) | Verified in fixtures. A stream disconnect does not cancel durable execution. |
| [broker](../maple/broker/) | [In-memory, file and NATS delivery](../tests/broker/) | Partial. An unroutable message and a task with an uncertain effect need different handling. |
| [discovery](../maple/discovery/) | [Registration, matching and failure detection](../tests/discovery/) | Partial. Distinguish registry liveness from worker capacity. |
| [resources](../maple/resources/) | [Allocation, negotiation and leases](../tests/resources/) | Partial. No site capacity claim from a local allocation. |
| [task_management](../maple/task_management/) | [Queues, scheduling and retries](../tests/task_management/) | Verified for selected backends. File queues and PostgreSQL have different recovery contracts. |
| [state](../maple/state/) | [Storage, consistency and synchronization](../tests/state/) | Partial. See the [persistence inventory](persistence-inventory.md) for backend boundaries. |
| [error](../maple/error/) | [Retry, fallback and breaker behavior](../tests/error/) | Verified in fixtures. Opaque calls cannot inherit a generic retry policy. |
| [monitoring](../maple/monitoring/) | [Metrics, health and distributed monitoring](../tests/monitoring/) | Partial. Collectors need a configured source and freshness checks. |
| [operations](../maple/operations/) | [Boundaries, tenant quotas and telemetry](../tests/operations/) | Partial. In-process capacity is distinct from a global quota. |
| [security](../maple/security/) | [Authorization, secrets and governance controls](../tests/security/) | Qualification. A local identity fixture does not qualify a production identity provider. |
| [adapters](../maple/adapters/) | [Protocol and framework translations](../tests/adapters/) | Qualification. Verify upstream versions before relying on interoperability. |
| [llm](../maple/llm/) | [Provider registry, capabilities and usage](../tests/llm/) | Qualification. [Workspace Qwen trial](qa/workspace50.md#local-qwen-trial) covered two responses with a local adapter. |
| [autonomy](../maple/autonomy/) | [Agents, handoffs, memory, tools, guardrails, approvals and graphs](../tests/autonomy/) | Partial. A thread history does not imply cross-session knowledge management. |
| [durable](../maple/durable/) | [Leases, journal, replay and operator decisions](../tests/durable/), [three-host drill](qa/three-host-pools.md) | Partial. Core resolve accepts verified evidence. Workspace had no safe exit from a terminal reservation. |
| [designer](../maple/designer/) | [Visual graph authoring and audit](qa/graph-designer.md) | Partial. A proposed graph and the materialized stages of a live run are separate artifacts. |
| [harness](../maple/harness/) | [Plan replay, outcome checks and recovery](qa/harness.md) | Verified on synthetic cases. Not proof of answer quality on a customer corpus. |
| [observe](../maple/observe/) | [Evals, token accounting, comparisons and budgets](observe-ai-controls.md) | Partial. Evidence matching alone cannot establish that rewritten wording is correct. |
| [connect](../maple/connect/) | Business, data, DevOps and workplace [connector qualification](qa/connect-qualification.md) | Qualification. Offline fixtures do not authorize real installations or external delivery. |
| [Bot](../apps/maple-bot/) | [Cited document support](qa/maple-bot.md) | Verified on its fixture. Domain-specific accuracy still requires evaluation. |
| [Web](../apps/maple-web/) | [Browser runtime and integration tests](../apps/maple-web/tests/) | Partial. Demo-page permissions are narrow by design. |
| [Workspace](../apps/maple-workspace/) | [Durable drafting, two gateways, review and usage](qa/workspace50.md) | Partial. One blocked reservation can prevent new work in its tenant. |
| [Management Studio](../tools/) | [Capability catalog](studio-capabilities.md), [operator coverage](studio-operator-coverage.md), [incident triage](../tools/_studio_incidents.py) | Partial. Seeing an incident confers no authority to resolve it. |
| [n8n integration](../n8n-integration/) | [Workflow nodes and tests](../n8n-integration/tests/) | Qualification. No live n8n deployment tested here. |
| [Installation](../tests/installation/) | [Enterprise acceptance and deployment checks](enterprise-verification.md) | Qualification. A provider-neutral Job verifies installation. It does not deploy a production worker fleet. |

See the detailed [Core mapping](studio-core-coverage.md), [application mapping](studio-app-coverage.md) and [historical verification](qa/enterprise-qualification.md) for the underlying capabilities.

## Decisions

| Phase | Missing at baseline | Reuse and acceptance boundary |
|---|---|---|
| 51 | Release a terminal Workspace reservation without inventing an outcome | Authenticate separately, preserve the Core incident, record a closure and prevent reuse of the request ID. |
| 52 | Explain and exercise specialist selection outside the running gateway | Local deterministic handbook routing only. No arbitrary dispatch. |
| 53 | Inspectable cross-process topic recall with a fresh start | Local synthetic state scoped by tenant and thread. No import of live gateway records. |
| 54 | Compare actual wording against matched controls | Offline versioned report. A passing heuristic is advisory. |
| 55 | Explain a particular run using its actual task and event records | Local report. Existing [Designer](graph-designer.md) remains the authoring surface. |
| 56 | Repeatable replica configuration for a private lab | Scale processes on one machine. Leave Kubernetes cluster verification separate. |
| 57 | Matched checks of correctness and latency under different replica counts | Report observations for this machine. No market ranking from different workloads. |

Deferred by scope are new browser controls, production recovery, external connectors, multi-host execution, a full-rate 24-hour soak, registry publication and direct competitor testing. No permanent deletion or automatic replay of uncertain effects is authorized.
