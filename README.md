<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/MAPLE-MuseoModerno-dark.png">
    <img src="assets/MAPLE-MuseoModerno-white.png" alt="MAPLE" width="380">
  </picture>
</div>

# MAPLE · Multi Agent Protocol Language Engine

**Build agents that exchange typed messages, pause for human decisions and recover work after a restart.** Start with two Python objects. Connect processes through NATS when they need to communicate across hosts. Use PostgreSQL when a result must outlive its caller.

[![Version](https://img.shields.io/badge/version-2.2.0-brightgreen)](VERSION)
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-blue)](pyproject.toml)
[![CI](https://github.com/maheshvaikri-code/maple-oss/actions/workflows/ci.yml/badge.svg)](https://github.com/maheshvaikri-code/maple-oss/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

[Quick Start](#quick-start) · [Capabilities](#features-and-capabilities) · [Architecture](#architecture) · [Studio](#management-studio) · [Runtime guide](docs/runtime-guide.md) · [Changelog](CHANGELOG.md)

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

## Installation

For the packaged Python runtime, install `python -m pip install maple-oss` in a virtual environment. [VERSION](VERSION) tracks the 2.2.0 release baseline. This guide describes the **development checkout**. Use it for the applications, operator tools and newer runtime features.

[Get the source](https://github.com/maheshvaikri-code/maple-oss) and open the repository root. Use Python 3.12 for the examples below. [CI](.github/workflows/ci.yml) tests 3.10–3.12. The durable driver needs 3.11 or later.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m maple.cli doctor --json
```

On Windows activate with `.venv\Scripts\Activate.ps1`. The doctor runs offline. Look for `"ready": true`. It checks local capabilities, without probing a broker, database or model provider.

## Quick Start

Save this as `echo_demo.py` and run `python echo_demo.py` to send one request and check who replied. Both agents share a broker in memory. No service, API key or model is required.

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

## Architecture

An invoice workflow illustrates three separate decisions. For live traffic, the broker routes a request. A policy determines whether the next step needs a reviewer. The durable backend records progress so a replacement worker can resume from committed state.

```mermaid
flowchart LR
    A[Caller] --> B{Delivery}
    B -->|Live message| C[Memory, file or NATS broker]
    C --> D[Agent handler]
    B -->|Recoverable job| E[(PostgreSQL)]
    E <-->|Claim and settle| F[Worker pool]
    D --> G[Guarded action]
    F --> G
    G -->|Review required| H[Human decision]
    G -->|Allowed| I[Configured tool]
    E --> J[Management Studio]
    D -.-> K[Observe]
    F -.-> K
```

### Running distributed agents from this checkout

| If you need… | Choose | Where state lives |
| --- | --- | --- |
| A local application or test | [In-memory messaging](#quick-start) | One process and broker scope |
| Separate processes on one machine | [FileBroker](docs/runtime-guide.md#running-distributed-agents-from-this-checkout) | Shared local spool, with handlers in each process |
| Live requests across machines | [NATS worker and requester](docs/runtime-guide.md#try-a-worker-and-requester) with `.[nats]` | Shared transport, process-local calls and handlers |
| A result after disconnect or restart | [Durable exchange](docs/durable-exchange.md) or [workflow](docs/durable-runtime.md) with `.[durable]` | PostgreSQL receipts and committed progress |

[Multi-process NATS trial](docs/distributed-agents.md) · [Cross-host controls](docs/distributed-hardening.md) · [State durability](docs/state-durability.md) · [Worker pools](docs/agent-pools.md)

### Durable workflows

For an invoice, validate the inputs before requesting approval. Keep the decision tied to the exact proposal. If an external call loses its response, inspect the effect record before another attempt.

```mermaid
flowchart TD
    V[Validate invoice] --> P{Policy}
    P -->|Deny| D[Stop]
    P -->|Review| R{Reviewer decision}
    R -->|Reject| D
    R -->|Approve| E[Record intent and attempt action]
    P -->|Allow| E
    E -->|Confirmed| C[Commit result]
    E -->|Outcome unknown| U[Reconcile before retry]
```

A replacement worker needs compatible handlers and permissions. [Guarded distributed graphs](docs/distributed-guardrails.md) run parallel branches on one worker. [Recovery drills](docs/runtime-guide.md#scheduling-and-recovery) explain how to test gateway loss, writer loss and combined failures with disposable resources.

## Features and capabilities

| Task | Entry point | What to verify |
| --- | --- | --- |
| Build a tool-using agent | [AutonomousAgent](docs/runtime-guide.md#autonomous-agent-with-a-safe-local-tool) · [Harness](docs/harness.md) | Check attempted tools, denied paths, deadlines and costs before granting access. |
| Coordinate a team | [Orchestration](docs/runtime-guide.md#multi-agent-orchestration) · [Mailbox](docs/mailbox.md) | Use `research#aroora.ai` for display and structured name and domain fields on the wire. Federation requires explicit trust. |
| Design workflows | [Graph Designer](docs/graph-designer.md) · [Core and Web interoperability](docs/workflow-interop.md) | Inspect typed routes, fork and join behavior, version changes and export limits. |
| Require human review (HITL) | [Approval points](docs/runtime-guide.md#human-in-the-loop-hitl) · [Guardrails](docs/guardrails-foundation.md) | Attach a policy at the intended stage and enforce it in the executor. |
| Retain context | [Sessions and events](docs/runtime-guide.md#sessions-events-and-code-blocks) · [Retrieval](docs/retrieval-lifecycle.md) | Check permissions, expiry, deletion, citations and restore behavior. |
| Connect external systems | [Connect](docs/connect.md) · [Ten protocol adapters](docs/runtime-guide.md#integrations-and-protocol-boundaries) | Run `python -m maple.connect inventory` to inspect 195 operations, including WhatsApp and Telegram. A call needs a handler, grants and any required approval. |
| Answer questions from local text | [MAPLE Bot](apps/maple-bot/README.md) | Install the separate app and check answers against its sample corpus. |
| Coordinate browser workers | [MAPLE Web](apps/maple-web/README.md) | Compare offers locally. The extension can change only the demo budget and delivery deadline after preview and confirmation. |
| Govern access | [Identity](docs/enterprise-identity.md) · [Governance](docs/governance.md) | Check actor, tenant, scope, classification and revocation. |

### Observe and evaluation

Follow a run from [agent and workflow events](docs/observe.md) to evaluation outcomes, latency, token usage and estimated cost. Use [AI controls](docs/observe-ai-controls.md) for signed comparisons, replay and shared budgets. Synthetic charges are illustrative. Reconcile real usage with provider records.

## Management Studio

[Studio](docs/management-studio.md) is an internal browser console scoped to one tenant and workspace per operator process. Search for an agent, open its assigned runs and inspect the task behind an incident. In [Workbench](docs/studio-workbench.md), compare evaluations, examine Connect permissions and review recovery evidence.

[![Studio showing workflow incidents and the tasks involved](docs/qa/studio-29-incidents.png)](docs/studio-29.md)

For the [review lab](docs/studio-pilot.md), use a private unprivileged POSIX account, Python 3.12 and PostgreSQL 17 tools on your PATH. From the checkout with the virtual environment active, run

```sh
python -m pip install -e '.[durable,security]'
python -m tests.studio_lab --submissions
```

Keep the terminal private and open. Each role gets its own loopback URL and session key. Open the two roles in separate browser profiles. Give the separate approval key only to the reviewer. Press Enter in the terminal to end the lab.

The reviewer checks the exact draft before approving or rejecting it. The disposable lab runs fixed synthetic handlers only. Optional decision receipts preserve review evidence. Restarting discards live execution state. Production workflow writes and uncertain effects stay blocked.

[Capability inventory](docs/studio-capabilities.md) · [Light theme](docs/qa/studio-capabilities-light.png) · [Dark theme](docs/qa/studio-capabilities-dark.png) · [Operator reference](docs/runtime-guide.md#management-studio)

## Find a familiar workflow

Use these categories to locate the part of MAPLE worth evaluating. Each row names a common use case. It makes no claim of API compatibility, feature parity or equivalent production performance.

| Market category | Familiar tools | MAPLE starting point |
|---|---|---|
| Agent development | LangChain, OpenAI Agents SDK, Microsoft Agent Framework | [MAPLE Core and Harness](docs/harness.md) |
| Stateful agent orchestration | LangGraph, CrewAI | [MAPLE Autonomy and Graph](docs/local-guardrails.md) |
| Durable execution | Temporal, Restate, DBOS | [MAPLE Durable](docs/durable-runtime.md) |
| Business process automation | Camunda, n8n | [MAPLE Workflows and Connect](docs/conditional-workflows.md) |
| AI observability | LangSmith, Langfuse, Arize Phoenix | [MAPLE Observe](docs/observe.md) |
| Agent evaluations | LangSmith, Braintrust, DeepEval | [MAPLE Evals and Harness](docs/observe-ai-controls.md) |
| Enterprise agent infrastructure | Amazon Bedrock AgentCore, Microsoft Foundry | [MAPLE Distributed Runtime](docs/agent-pools.md) |
| Enterprise integration | n8n, Workato, MuleSoft | [MAPLE Connect](docs/connect.md) |
| Agent operations | LangSmith Deployment, Temporal Web | [MAPLE Management Studio](docs/management-studio.md) |
| Browser-native agents | Browser agent SDKs and web automation platforms | [MAPLE Web](apps/maple-web/README.md) |
| Agent communication | A2A, MCP and messaging frameworks | [MAPLE Protocol and Mailbox](docs/mailbox.md) |

## Changes in this checkout

- **Workflows** gained [Core and Web migration checks](docs/workflow-interop.md) and a [worker recovery comparison](docs/workflow-benchmarks.md).
- **Observe and Connect** gained [signed evaluation comparisons and budget checks](docs/observe-ai-controls.md) and [offline connector verification](docs/connect-qualification.md).
- **Studio** added [incident investigation, historical trends and extension review](docs/studio-29.md). The [supervised pilot](docs/studio-pilot.md) covers rejected, withdrawn and approved drafts and a lost response.
- **Release checks** now compare fixture evidence across fresh processes. See [Phase 45 results](docs/qa/enterprise-qualification.md) and the [full changelog](CHANGELOG.md).

## Enterprise qualification

Run `python -m tools.enterprise_qualification` in a development checkout with the test dependencies installed. Three fresh interpreters each run 20 iterations of delivery, review, lifecycle and quality checks. Look for `"passed": true` and `"completed_batches": 3`. The report always keeps `"release_ready": false`.

| Decision | Evidence |
| --- | --- |
| What can we reproduce locally? | [Phase 30–45 coverage and open gates](docs/enterprise-30-45.md) · [Phase 45 results](docs/qa/enterprise-qualification.md) |
| Can we install, restore and recover? | [Operational checks](docs/enterprise-verification.md) · [Three-host pool trial](docs/qa/three-host-pools.md) |
| How should we measure performance? | [Workflow benchmarks](docs/workflow-benchmarks.md) · [Supervised Studio pilot](docs/studio-pilot.md) |
| How do we check a build? | [Evidence verification](docs/evidence-verification.md) · [Release history](CHANGELOG.md) |

Production deployment, cross-host recovery under target conditions, independent assessment, representative benchmarks, the deferred 24-hour soak, operational sign-off and human release approval remain separate gates.

## Explore the repository

- **Build** with the [API reference](docs/api-reference.md), [Core recipes](docs/runtime-guide.md#core-recipes), [examples](examples/README.md) and [protocol specification](docs/Protocol_Language_Specification.txt).
- **Try** [adapter demos](demo/README.md) or the [standalone demo package](demo_package/README.md). The [n8n companion](n8n-integration/README.md) supports workflow inspection while its client module is missing.
- **Operate** with the [runtime guide](docs/runtime-guide.md), [troubleshooting guide](docs/troubleshooting.md) and [architecture decisions](docs/adr/).
- **Track changes** in the [unreleased changelog](CHANGELOG.md#unreleased), [capability ledger](docs/agent-framework-parity.md) and [launch materials](LAUNCH/README.md).

<details>
<summary>Implementation languages</summary>

[![TypeScript for MAPLE Web](https://img.shields.io/badge/TypeScript-Web-3178C6?logo=typescript)](apps/maple-web/src/)
[![JavaScript for Graph Designer](https://img.shields.io/badge/JavaScript-Designer-F7DF1E?logo=javascript)](maple/designer/static/canvas.js)
[![SQL for PostgreSQL](https://img.shields.io/badge/SQL-PostgreSQL-4169E1?logo=postgresql)](maple/durable/schema.sql)
[![HTML for Graph Designer](https://img.shields.io/badge/HTML-Designer-E34F26?logo=html5)](maple/designer/static/index.html)
[![CSS for Graph Designer](https://img.shields.io/badge/CSS-Designer-663399?logo=css)](maple/designer/static/style.css)

</details>

## Contributing

For a development environment with the optional model and adapter dependencies, install the extras below. Use synthetic inputs and isolated services for integration tests. See [test prerequisites](docs/runtime-guide.md#testing-and-quality).

```bash
python -m pip install -e ".[dev,llm,security,adapters]"
python -m pytest tests/ -q
```

Keep behavior changes covered by tests, preserve local versus hosted
boundaries, and update the relevant docs, changelog, and review/QA artifact.

## License and attribution

This checkout uses the [Apache License 2.0](LICENSE). Earlier distributions retain their original terms. You can use it in open source projects, proprietary products and hosted services.
[Enterprise support](COMMERCIAL_LICENSE.md) is optional.

Created by [Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)](ATTRIBUTION.md).
