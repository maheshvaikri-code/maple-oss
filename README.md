<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/MAPLE-MuseoModerno-dark.png">
    <img src="assets/MAPLE-MuseoModerno-white.png" alt="MAPLE" width="380">
  </picture>
</div>

# MAPLE · Multi Agent Protocol Language Engine

**Build AI agents that work together, ask for approval and pick up where they left off.**

MAPLE is an open-source protocol and Python runtime for multi-agent applications. Agents exchange typed messages, use tools and hand work to specialists. Graph workflows let a person review an exact draft before a tool acts. Observe tracks the decisions, latency, tokens and cost behind each run.

Start in one Python process. Add NATS for live messages across hosts and PostgreSQL for work that must survive a restart.

[![Version](https://img.shields.io/badge/version-2.2.0-brightgreen)](VERSION)
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-blue)](pyproject.toml)
[![CI](https://github.com/maheshvaikri-code/maple-oss/actions/workflows/ci.yml/badge.svg)](https://github.com/maheshvaikri-code/maple-oss/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

[Install](#installation) · [Try Workspace](#quick-start) · [Build in Python](#send-your-first-message) · [Components](#maple-ecosystem) · [Architecture](#architecture) · [Deploy](#deployment-guide) · [Runtime guide](docs/runtime-guide.md) · [Changelog](CHANGELOG.md)

[![MAPLE Workspace showing a returns question, the source article, three completed agent stages and an editable reply](docs/qa/workspace50.png)](docs/workspace-runtime.md)

*The [multi-worker demo](docs/workspace-runtime.md) routes a returns question, finds the policy and checks the proposed answer. The author can edit the answer before a reviewer sees it.*

## Installation

For the examples and applications, use the source checkout and Python 3.12. [Download the source](https://github.com/maheshvaikri-code/maple-oss/archive/refs/heads/main.zip) and open the extracted folder, or clone it with Git.

```console
git clone https://github.com/maheshvaikri-code/maple-oss.git
cd maple-oss
```

Run these commands from the repository root on macOS or Linux. On Windows, replace the activation line with `.venv\Scripts\Activate.ps1` in PowerShell.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m maple.cli doctor --json
```

Look for `"ready": true`. The doctor checks local capabilities offline. Neither quick start needs a model key. [CI](.github/workflows/ci.yml) covers Python 3.10–3.12. PostgreSQL exercises require Python 3.11 or newer.

For the packaged Core library alone, use `python -m pip install maple-oss`. The [release baseline](VERSION) is 2.2.0. The Workspace and Studio launchers in this guide run from the checkout.

<details>
<summary>Quick-start languages</summary>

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

</details>

## Quick Start

Choose [a browser walkthrough](#review-a-support-reply) to try the approval flow or [a Python example](#send-your-first-message) to see how agents communicate. Both work offline after [installation](#installation).

### Review a support reply

Start with the single-process [Workspace preview](docs/workspace.md). It searches a local handbook and records a decision. The three-worker version pictured above adds a database and separate worker processes.

**Use a private terminal and synthetic data.** The launcher prints the session keys for both roles.

```sh
python -m tools.workspace
```

1. **Open two browser profiles.** Visit the printed loopback URL in each. Enter the author key in one and the reviewer key in the other. Keep both keys private and out of URLs.
2. **As the author**, ask **How do I reset my password?** Check the **Sign-in recovery** citation. Edit the draft and choose **Submit for review**.
3. **As the reviewer**, choose **Refresh**. Reject the draft to request a change, or approve the exact revision you see. Refresh as the author to see the result.

Approval creates a local receipt. No message goes to a customer. To see a refusal, start a new question about Neptune. A reply with no matching source cannot be submitted.

Sign out in both profiles. Press Enter in the terminal to invalidate the keys and discard this session. To keep a synthetic review across restarts, [configure a private store](docs/workspace.md#resume-after-restart).

### Send your first message

Prefer to build the agent yourself? Save this as `echo_demo.py` in the checkout and run `python echo_demo.py`. The two agents share an in-memory broker.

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

Expected output

```text
worker Hello, MAPLE!
```

The caller checks the sender and reply type. Change the input to `I cannot sign in` and the worker will echo the ticket. Next, [give it a classification tool](#give-an-agent-a-tool) or [pause a workflow for approval](#put-a-human-in-the-loop).

<details>
<summary><strong>Trace the request, reply and timeout</strong></summary>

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

</details>

For a second offline check, run `python -m maple.cli harness test`. [Harness](docs/harness.md) checks the outcome and the attempted tool sequence, including denied and over-budget cases. The simulated ticket uses no external account. Use the Python API to set the allowlist, deadlines, declared costs and expected output. With the durable extra, [rehearse worker loss](docs/harness.md#exercise-recovery) or [inspect an existing receipt](docs/harness.md#inspect-a-real-receipt) before deciding whether to retry.

## Why MAPLE?

A customer asks for a password reset. The agent finds the right article, an author edits the reply and the ticket system accepts it. Then the worker crashes before recording success. Should its replacement post the reply again?

Check the ticket service for a receipt first. If the outcome is still unknown, pause for reconciliation. Four parts of MAPLE help you make that decision.

- **Control what an agent can do.** Give each specialist a set of tools, restrict the context it receives and check policy before it acts.
- **Keep people in the workflow.** Let a model propose a response while fixed rules decide when a reviewer must approve the exact draft.
- **Recover interrupted work.** Persist progress and receipts in PostgreSQL. When an external update has an uncertain outcome, pause for reconciliation.
- **Check how the result was reached.** Test tool order and refusal paths, then inspect workflow events, evaluation scores, token usage and cost.

```mermaid
flowchart LR
    T[Ticket] --> C[Classify]
    C --> L[Find a source]
    L --> D[Draft response]
    D --> R{Reviewer}
    R -->|Revise| D
    R -->|Approve| S[Authorized handler]
    S --> E[Verify receipt]
```

## MAPLE ecosystem

Pick a starting point by task. The [full capability catalog](#features-and-capabilities) links each feature to its implementation or guide.

| What you want to do | Start here | What it provides |
| --- | --- | --- |
| Build an agent or a team | [Core and Autonomy](#agent-development) | Typed messages, model adapters, tools, memory, retrieval and delegation |
| Design a process | [Graph Designer and workflows](#workflow-orchestration) | Typed routes, parallel steps, guardrails and human decisions |
| Coordinate across hosts | [Distributed execution](#distributed-execution) · [Mailbox](#mailbox-and-federation) | Discovery, live messaging, domain addresses, worker pools and durable receipts |
| Connect a business system | [Connect and adapters](#integrations) | Host-controlled operations, permissions, approvals and audit history |
| Build a user-facing application | [Workspace](#maple-workspace) · [Bot](#maple-bot) · [Web](#maple-web) | Reviewed replies, cited answers, browser workers and embeddable components |
| Test agent behavior | [Harness](#give-an-agent-a-tool) · [Evals](#observe-and-evaluation) | Outcome, tool sequence, route coverage and recovery checks |
| Operate a workspace | [Observe](#observe-and-evaluation) · [Management Studio](#management-studio) | Trace and cost reports, incident investigation, review queues and governance |
| Investigate an alternative decision | [Time Travel](#replay-a-checkpoint-and-try-another-decision) | Replay a checkpoint, branch offline and compare results without changing the original |

This guide covers the **development checkout**. See [release status and qualification](#roadmap-and-releases) for the packaged Core baseline, private previews and remaining production checks.

## Architecture

The application decides which actions to expose. MAPLE routes live requests to agents or assigns recoverable work to a pool. Both paths can check policy before invoking a tool. The host can send execution events to Observe and give Studio scoped access to workflow records.

```mermaid
flowchart TD
    App[Application or service] --> Core[MAPLE Core]
    Core -->|Live request| Broker[Memory, file or NATS broker]
    Core -->|Durable submission| DB[(PostgreSQL)]
    Broker --> Agent[Agent handler]
    DB <-->|Claim and commit| Pool[Worker pool]
    Agent --> Gate{Action policy}
    Pool --> Gate
    Gate -->|Allow| Tool[Registered tool or Connect operation]
    Gate -->|Review| Human[Human decision]
    Human -->|Approved draft| Tool
    Gate -->|Deny| Stop[Stop before dispatch]
    Agent -. Events .-> Observe[Observe]
    Pool -. Events .-> Observe
    DB -->|Scoped reads| Studio[Management Studio]
    Observe -. Reports .-> Studio
```

### Where MAPLE fits in your stack

| Boundary | What crosses it | What you still control |
| --- | --- | --- |
| [Browser to application](#connect-an-agent-to-your-ui) | A user turn, streamed text, tool events and a state snapshot | Authentication, allowed tools and the decision to submit a draft |
| [Agent to agent](#distributed-execution) | Typed requests and correlated replies over a shared broker | Agent identity, transport security and deadlines |
| [Workflow to worker](#durable-workflows) | A leased task, its generation and a committed result | Which actions can be retried and how to reconcile uncertain effects |
| [Agent to external system](#maple-connect) | A named operation and validated arguments | Credentials, grants, approval rules and the actual handler |
| [Runtime to operator](#observe-and-evaluation) | Events, evaluation results, usage and receipts | Which fields to collect, who can inspect them and retention |

These boundaries can be combined. For example, a live message can alert a worker to new work while PostgreSQL holds the authoritative result. A broker acknowledgment alone cannot prove that a ticket was updated.

## Core concepts

### Four concepts to start with

An **agent** is a participant with an identity and handlers. A **message** carries a type, a payload and routing information. A **broker** moves messages between participants. A **workflow** defines which steps may run and in what order. The storage you choose determines how much of that work survives a restart.

A Python function can handle a message on its own. Add a model when a step needs interpretation, such as turning a free-form description into a proposed category. Keep decisions such as who may post a response in explicit application policy.

### Read the exchange

The worker registers its handler before it starts. The caller asks the broker to deliver an `ECHO` request to `worker`. The worker returns a new message, and MAPLE correlates the reply with the waiting request. The caller also checks the sender and reply type before using the payload.

A [classifier](#give-an-agent-a-tool) can route a sign-in question to the accounts queue.

| What you observed | What you can conclude | What to do next |
| --- | --- | --- |
| A send succeeded | The transport accepted the message under its delivery contract. | Wait for a reply if another step depends on the outcome. |
| A matching reply arrived | The caller received a response for its request. | Inspect the application result before declaring success. |
| The deadline expired | The caller lacks a timely answer. The worker may have acted. | Check the receipt or external record before repeating a write. |

### How to read this guide

Follow one ticket from “I can’t sign in” to an approved response. The Python examples run independently, so you can start at any chapter. They use synthetic data. The only updates in the recovery exercise go to a local test service.

| Level | Build or investigate | You will need |
| --- | --- | --- |
| **Basics** | [Send a request](#quick-start) and read the reply | Python and Core |
| **Building agents** | [Test a tool](#give-an-agent-a-tool), [retrieve a source](#give-the-agent-evidence) and [review a draft](#put-a-human-in-the-loop) | Core, no model key |
| **Applications** | [Choose Workspace, Bot, Web or Connect](#bring-the-workflow-into-an-application) | The relevant application or connector |
| **Distributed systems** | [Connect processes](#running-distributed-agents-from-this-checkout) and [address agents across domains](#mailbox-and-federation) | NATS for the live exchange |
| **Recovery** | [Crash a worker and inspect the outcome](#rehearse-a-worker-crash) | PostgreSQL 17 tools and the durable extra |
| **Operations** | [Evaluate a run](#observe-and-evaluation), [investigate in Studio](#management-studio) and [qualify a build](#enterprise-qualification) | A private development environment |

## Features and capabilities

Expand a group for the implementation, setup guide and first exercise. **Core** means code you can call from Python. **Optional** means you must supply additional configuration, packages or services. **Preview** and **lab** identify limited or private paths that need separate qualification. Each component guide describes its own support boundary.

<details>
<summary><strong>Core, agent development, tools, memory, graphs and human review</strong></summary>

### Core, agents and workflow design

| Component | How it works | Guide or first exercise |
| --- | --- | --- |
| Core messaging | Typed messages, handlers, direct requests, correlated replies, publish/subscribe and explicit error results. | [Quick Start](#quick-start) · [Result handling](docs/details_Result_Type.md) |
| Protocol and types | Message structure, type conventions, payload validation and serialization across participants. | [Protocol specification](docs/Protocol_Language_Specification.txt) · [Types](docs/type-system.md) |
| Resources and tasks | Negotiate CPU, memory, bandwidth, time and token needs. Track capacity, consumable budgets, task ownership and lease fencing. | [Resource primitives](docs/runtime-guide.md#resource-and-reliability-primitives) · [Task management](maple/task_management/) |
| Autonomous agents | Synchronous and asynchronous reasoning loops, model routing, structured outputs, repair, cancellation and bounded turns. | [Agent execution](docs/runtime-guide.md#agent-execution-and-tools) · [Provider implementations](maple/llm/) |
| Tools and delegation | Schema-bound calls, allowlists, timeouts, approval, agent-as-tool calls, specialist handoffs and limited context transfer. | [Tool walkthrough](#give-an-agent-a-tool) · [Team setup](docs/runtime-guide.md#multi-agent-orchestration) |
| Graph workflows | Typed state, conditional routes, fork and join, nested workflows, bounded cycles, node retries and checkpointed resume. | [Graph Designer](docs/graph-designer.md) · [Portable Core and Web graphs](docs/workflow-interop.md) |
| Human input and approval | Suspend work, collect validated responses, check actors and resume a matching revision. | [Review example](#put-a-human-in-the-loop) · [Human control](docs/runtime-guide.md#human-in-the-loop-hitl) |
| Guardrails | Evaluate tenant and revision-specific rules around runs, model calls, tools, memory, handoffs and workflow stages. | [Define policy](docs/guardrails-foundation.md) · [Simulate faults](docs/guardrail-integrations.md) |
| Sessions and artifacts | Compact histories, fork saved session data, checkpoint runs and retain code blocks as data. Trusted handlers require host control. | [Session recipes](docs/runtime-guide.md#sessions-events-and-code-blocks) · [Code block handling](docs/runtime-guide.md#code-blocks-remain-data) |
| Retrieval and memory | Working and episodic memory, chunking, cursor ingestion, lexical and vector indexes, reranking and source citations. | [Cited lookup](#give-the-agent-evidence) · [Persistent retrieval](docs/retrieval-lifecycle.md) |
| Harness | Replay synthetic tool plans, verify outcomes and order, enforce declared budgets and rehearse recovery. | [Harness API and CLI](docs/harness.md) |
| Local RunServer and RunClient | Scope local workflow, agent, task, approval, handoff, event and checkpoint operations to authorized callers. | [Runtime capabilities](docs/runtime-guide.md#workflows-sessions-memory-and-human-control) · [HTTP contracts](docs/request-contracts.md) |

</details>

<details>
<summary><strong>Messaging, federation, durable state, recovery and scheduling</strong></summary>

### Communication, shared state and execution

| Component | How it works | Guide or first exercise |
| --- | --- | --- |
| Brokers | In-memory scopes, a one-host file spool and optional live NATS messaging with bounded queuing. | [Transport selection](#running-distributed-agents-from-this-checkout) · [Reconnect behavior](docs/qa/nats-reconnect.md) |
| Directed routing preview | Resolve registered peers and send scoped notices over a separately authenticated NATS channel. | [Routing](docs/secure-routing.md) · [Identity rotation](docs/identity-drill.md) |
| Mailbox | Domain-qualified addresses, structured packets, external references, duplicate suppression, delivery receipts and legacy translation. | [Federation](#mailbox-and-federation) · [Protocol](docs/mailbox.md) |
| Durable exchange | Persist a single request and reply across disconnects. Bound queued work per workspace. | [Provision the exchange](docs/durable-exchange.md) · [Quotas](docs/exchange-quota.md) |
| Resumable stream preview | Persist ordered chunks and advance a receiver cursor across restarts using a private SQLite file. | [Resume a stream](docs/resumable-streams.md) |
| Workflow Time Travel | Rerun registered workflows from checkpoints, apply reducers, branch decisions and compare models in a private lab. | [Python quickstart and retention guide](docs/workflow-time-travel.md) |
| Time Travel | Inspect saved checkpoints, branch a synthetic procurement workflow and compare supplier, delivery and usage changes. | [Studio debugger and Python guide](docs/time-travel.md) |
| Durable execution | Register workers, claim with leases, pin definitions, persist decisions, reconcile effects and replay receipts. | [Ticket exercise](docs/durable-runtime.md) · [Readiness](docs/durable-readiness.md) |
| Shared context | Store workspace facts and recover conversation state. Scope access carefully because coordination participants can read workspace checkpoints. | [Shared context](docs/shared-context.md) · [Coordination](docs/coordination.md) |
| Ownership recovery | Transfer an authorized checkpoint or recover it after removal of the previous owner’s grant. | [Continuity](docs/state-continuity.md) · [Succession](docs/succession.md) |
| Scheduling labs | Match skills, enforce quotas, reserve work across controllers and test takeover and gateway recovery. | [Placement](docs/studio-orchestration.md) · [Scheduling](docs/studio-scheduler.md) · [Multi-site trial](docs/studio-multisite.md) |

</details>

<details>
<summary><strong>Applications, SDKs, integrations and operations</strong></summary>

### Applications and integrations

| Component | Working structure | Guide or first exercise |
| --- | --- | --- |
| MAPLE Workspace | Cited replies, AG-UI tool and state events, restartable review receipts, shared PostgreSQL drafts, optional local Qwen and Studio usage reports. | [Private preview](docs/workspace.md) · [Team lab](docs/workspace-team.md) · [Enterprise lab](docs/workspace-enterprise.md) · [Durable workers](docs/workspace-runtime.md) |
| Workspace browser SDK | Same-origin JavaScript client for conversation state, specialist results and runtime streams. Version 1.0.0 ships in the checkout. | [SDK contract](docs/workspace-sdk.md) · [Source](apps/maple-workspace/workspace-sdk.js) |
| MAPLE Bot | Local document reader, passage matching, cited answers and optional event recording. | [Bot CLI](apps/maple-bot/README.md) |
| MAPLE Web | Module workers, IndexedDB, SDK, static networks, local extension, paired gateway and browser reports. | [Web app](apps/maple-web/README.md) · [Networks](apps/maple-web/NETWORKS.md) · [Web Fleet](apps/maple-web/FLEET.md) |
| MAPLE Connect | Catalog, host handlers, grants, review, credential resolution, audit, quotas and circuit controls. | [Operation families](#maple-connect) · [Management](docs/connect-phase7.md) |
| Management Studio | Browser sessions scoped to one tenant and workspace, capability search, workflows, agents, incidents, trends and policy reviews. | [Studio walkthrough](#management-studio) · [Coverage inventory](docs/studio-capabilities.md) |
| Skills, hooks and plugins | The host selects visible registered tools, hooks and connector releases. Studio checks ownership, declared permissions, exact versions and approvals. Inspection installs nothing. | [Extension review](docs/studio-29.md#extension-review) · [Host binding](tools/_studio_extensions.py) |
| Companion projects | Local adapter demonstrations, example workers and historical dashboard helpers. The n8n client module is missing, so only inspect its workflow exports. | [Examples](examples/README.md) · [Demos](demo/README.md) · [n8n inspection](n8n-integration/docs/README-DETAILED.md) |

</details>

## Agent development

**Build an agent** with the [MAPLE Agents Python SDK](docs/agents.md). Start with a simulated model and a typed tool, add cited retrieval and scoped memory, then compose trusted stages. The [Studio playground](docs/agents.md#use-studio) previews three patterns on synthetic examples without submitting a job.

```python
from maple.agents import agent, simulated

assistant = agent("desk", model=simulated(lambda goal: f"Received {goal}"))
assert assistant.run("order 42").output == "Received order 42"
```

**Run agents** with the [MAPLE Agent Harness](docs/agent-harness.md). A local supervisor gives each synthetic specialist one bounded turn, saves its result and waits for an independent reviewer before releasing output. Reopen the private journal between steps, replay the evidence or start a new branch. In [Build → Agent Harness](docs/harness-workspace.md), edit synthetic supplier quotes, compare strategies, delegate checks to local processes and gate the archive lookup separately from report release.

**Test agents** with the [MAPLE Test Harness](docs/harness.md). Use the existing `maple harness` commands to exercise tool policies, expected failures and recovery drills.

Build the smallest useful specialist first. Give it one tool and a clear success condition. Once its decisions are reproducible, add a model, a source of evidence or a handoff to another agent.

### Give an agent a tool

A tool pairs a name and an argument schema with a handler supplied by the host. Start by testing the handler and its limits directly. That makes a routing mistake easy to reproduce, even if you later let a model choose which tool to call.

This example maps a synthetic login issue to the accounts queue. Harness supplies the input, permits exactly one tool and checks both the result and the path used to reach it.

<details>
<summary><strong>Run the tool and check its execution with Harness</strong></summary>

```python
from maple import Result
from maple.autonomy.tools import Tool
from maple.harness import HarnessCall, run_harness

def classify(subject):
    return Result.ok("account" if subject == "login" else "other")

classifier = Tool(
    name="classify",
    description="Choose a support queue for a synthetic ticket",
    parameters={
        "type": "object",
        "properties": {"subject": {"type": "string"}},
        "required": ["subject"],
    },
    handler=classify,
)

report = run_harness(
    [HarnessCall("classify", {"subject": "login"})],
    tools=[classifier],
    allowlist={"classify"},
    costs={"classify": 1},
    max_calls=1,
    max_cost=1,
    timeout_seconds=5,
    expected_tools=["classify"],
    expected_output="account",
)
assert report.passed
print(report.to_dict())
```

</details>

Look for `outcome_passed` and `trajectory_passed`. Change only `expected_output` to `"other"` and inspect the report before the assertion. The tool order still matches, but the answer fails evaluation. An evaluation can detect that error after the call. Put checks that must prevent an action **before** dispatch.

### Add autonomy where it helps

For a free-form request, an `AutonomousAgent` can ask a model to choose a tool or return a final answer. The host supplies a provider, the registered tools and limits on reasoning steps and tokens. A bounded loop gives the model another turn after a tool returns. A fixed workflow is useful when the order of steps must remain predictable.

```mermaid
flowchart TD
    G[Goal and context] --> B{Within limits?}
    B -->|No| S[Stop with reason]
    B -->|Yes| M[Ask model]
    M -->|Final answer| F[Evaluate answer]
    M -->|Proposed call| V{Arguments and policy allow it?}
    V -->|No| X[Refuse before dispatch]
    V -->|Yes| T[Run registered handler]
    T --> O[Record result in context]
    O --> B
```

One agent can classify and draft. If account recovery and billing need different privileges, give each specialist only its own tools. A supervisor can delegate to a specialist and combine the results. Apply the receiving agent’s policy again at the handoff.

See the [bounded calculator tool](docs/runtime-guide.md#autonomous-agent-with-a-safe-local-tool) and [supervisor and specialist setup](docs/runtime-guide.md#multi-agent-orchestration). Keep provider credentials in the host environment. Harness cost units are declared by the application and are independent of provider billing.

### Give the agent evidence

The accounts queue tells us **who** should help. The support policy tells us **what** we can say. Store the current goal in working memory and search an approved collection for the relevant passage. Keep its source with the draft so a reviewer can check it.

<details>
<summary><strong>Run the cited lookup in Python</strong></summary>

```python
from maple import Document, InMemoryLexicalRetriever, SourceRef
from maple.autonomy import WorkingMemory

memory = WorkingMemory(max_tokens=2048)
memory.add("mission", "Draft a sign-in reply using the support handbook.")

handbook = InMemoryLexicalRetriever()
handbook.add_document(
    Document(
        document_id="account-17",
        text="For sign-in recovery, select Reset password on the login page.",
        source=SourceRef(uri="https://example.test/handbook/17", title="Sign-in help"),
    )
).unwrap()
hits = handbook.search("login recovery", top_k=1).unwrap()
assert hits
print(hits[0].chunk.source.uri)
```

</details>

The URI `https://example.test/handbook/17` is metadata. This lookup reads only the text supplied above. If no authorized passage supports a reply, route the question for review instead of inventing an answer.

| State | Example | How to keep it |
| --- | --- | --- |
| Working memory | Current objective and selected facts | Bound the context passed into a run. |
| Session and events | Conversation history and prior steps | Choose a [session store](docs/runtime-guide.md#sessions-events-and-code-blocks) and retention policy. |
| Searchable knowledge | Approved handbook passages | Use local lexical search or host-supplied embeddings. Test [permission changes, expiry and restore](docs/retrieval-lifecycle.md). |
| Workflow progress | Which draft is waiting for review | Choose a checkpoint store or the PostgreSQL runtime. |
| External outcome | The ticket service accepted update 17 | Retain the service receipt and correlate it with the workflow. |

## Workflow orchestration

The classifier can suggest a queue and the retriever can find a source. The workflow owns the sequence of decisions that turns those pieces into an approved response.

### Put a human in the loop

A draft can be accurate and still require approval. A graph defines the possible steps. A guardrail checks a proposed step against policy. In this example, a sensitive reply pauses at `node.enter` before the handler can append anything to a local list.

<details>
<summary><strong>Run the pause and resume example in Python</strong></summary>

```python
import json
from maple.autonomy.graph import GraphDefinition
from maple.autonomy.guardrails import Guardrails, StagePolicy, WorkflowGuard

policy = StagePolicy(json.dumps({
    "schema": 1, "tenant": "support", "revision": "v1",
    "stages": ["node.enter"],
    "rules": [{
        "id": "sensitive", "stage": "node.enter", "target": "post",
        "effect": "require_approval",
        "when": {"key": "risk", "op": "gte", "value": 2}
    }]
}))
gate = WorkflowGuard(Guardrails("support", policy))
graph = GraphDefinition(json.dumps({
    "version": 1, "name": "reply", "entry": "post",
    "state": {"risk": "integer", "draft": "string"},
    "inputs": ["risk", "draft"], "required_stages": ["node.enter"],
    "nodes": {"post": {"next": "__end__"}}
}))
outbox = []
flow = graph.compile(
    {"post": lambda ctx: outbox.append(ctx.state["draft"])}, boundary=gate
)
run = flow.run({"risk": 2, "draft": "Select Reset password."}).unwrap()
assert run.status == "interrupted" and not outbox
print(run.status, outbox)

# Simulate a reviewer in this offline example only.
if not gate.approve(run.interrupt_payload["request_id"], reviewer="lead"):
    raise RuntimeError("No approval granted")
done = flow.resume(run.run_id).unwrap()
assert done.status == "completed" and len(outbox) == 1
print(done.status, outbox)
```

</details>

Expect `interrupted []` followed by `completed ['Select Reset password.']`. The label `lead` simulates a decision. An application must authenticate the reviewer, show the exact proposed state from the trusted checkpoint and bind the decision to that request. A changed draft needs a new decision. The example sends no customer message.

### Extend the graph

Suppose one branch checks the account and another finds the relevant policy. Give the two branches distinct output keys. At the join, read both results before choosing a route. A missing source should end in a manual queue, even when the account check passed.

```mermaid
flowchart TD
    In[Receive ticket] --> A[Check account]
    In --> B[Find policy]
    A --> J{Both checks passed?}
    B --> J
    J -->|No| Manual[Manual queue]
    J -->|Yes| Draft[Draft reply]
    Draft --> Gate{Sensitive?}
    Gate -->|Yes| Review{Reviewer decision}
    Review -->|Reject| Stop[Stop without posting]
    Review -->|Approve| Post[Post approved draft]
    Gate -->|No| Post
```

**Run a reviewed workflow in production.** [Install a registered release](docs/production-runtime.md), start a supervised worker and have a second operator approve its fingerprint. Inspect readiness in **Settings → Environments**, submit through **Build → Workflows** or deliver a scheduled or authenticated event. Pause new work while accepted runs drain. The guide includes a model-backed agent, role grants and rollback.

**Operate a release.** [Separate Studio operator and approver sessions](docs/production-admin.md) can propose, approve, reject or pause a registered release in **Settings → Environments**. For a staged rollout, use the [campaign CLI](docs/production-rollout.md) to check signed model evaluations and cost, then require healthy pilot completions before expanding. [Poll worker and queue health](docs/production-health.md) and [rotate file-based credentials or reserve daily spend](docs/production-provider.md) on the worker host.

Choose the handoff that matches the application. [Bot and Workspace](docs/production-dialog.md) send a reviewed answer, [Web Fleet and Network](docs/production-web-host.md) submit an approved case and [Agent Harness, Mailbox and A2A](docs/production-tasks.md) route tasks for triage. Each trusted host pins the destination. See [production qualification](docs/qa/production-qualification.md) for the recovery, duplicate delivery and model tests.

For ordered steps, [Build → Workflows](docs/studio-workflows.md) supports a private versioned project library, typed mappings, parallel steps, conditional execution and independent release review in the offline lab. Test synthetic handlers, deliver a local event, check a due interval, inspect attempts, replay evidence or request rollback.

In the unified Management Studio lab, open [Build → Graph Designer](docs/studio-graph.md) to wire tasks visually, compose saved graphs with typed inputs, test guardrails and compare checkpoint paths. Use [execution threads](docs/graph-threads.md) to call a saved graph, run a local project agent with simulated models and branch at a stored checkpoint. Reviewers can inspect pinned versions and progress without seeing thread state values.

In the [unified Studio exercise](docs/studio-graph-delivery.md), propose a simulated graph in **Build → Graph Designer**, review the pinned version under **Governance → Human Approvals**, and launch it from **Execution → Workflow Runs**. A separate decision releases a paused step.

[Graph Designer projects](docs/graph-advanced.md) support multi-node editing, visual version comparisons and nested debugging. Bind a saved task to a local agent, map typed fields or specify fixed outputs. Run a suite before review, inspect coverage under **Quality → Evals** and follow event timing under **Quality → Observe**. For a longer exercise, use `--graph-home` to retain synthetic designs across sessions. Staging requires independent validation and approval. For local synthetic runs, [restart recovery](docs/graph-restart.md) retains PostgreSQL checkpoints and requires fresh review before work resumes.

For unattended execution, [register a reviewed graph](docs/registered-graphs.md) with a fixed handler release. Independent workers claim steps from PostgreSQL. Studio authors can confirm inputs, close the browser and reopen progress by run ID. Observers see the route and events. A separate approver grants the pending step. Try the isolated invoice example with `python -m tests.studio_graph_runtime_lab`.

Use `python -m maple.designer` on Python 3.11+ to open [Graph Designer](docs/graph-designer.md). Keep its editor and auditor links private. Use the editor to inspect a route and the auditor link to check the read-only view. The local designer uses synthetic fixtures. Press Ctrl+C to stop it.

For an agent, place checks around model calls, tools, memory access and handoffs. For a graph, protect the transition that would invoke the handler. [Simulate routes and inject faults](docs/guardrail-integrations.md) before binding real tools. A graph definition names handlers. The trusted host supplies their code and must pin the handler revision alongside the graph.

### Test the refusal paths

The built-in Harness ticket runs two tools, `classify` then `post`, each costing one unit. Run these commands separately. The two refusals intentionally exit with status 1.

| Command | Expected reason | Attempted tools |
| --- | --- | --- |
| `maple harness run` | `approval_denied` | classify |
| `maple harness run --approve --max-cost 1` | `cost_limit` | classify |
| `maple harness run --approve` | `passed` | classify, post |

The approval flag applies to this simulation only. A valid approval cannot increase the budget. The [Harness guide](docs/harness.md) explains the allowlist, cooperative deadline and individual tool costs.

## Distributed execution

Decide what the caller needs if the connection disappears. A live request is useful while both agents are online. For a result the caller can retrieve later, submit durable work and keep the receipt.

### Running distributed agents from this checkout

| If you need… | Choose | Where state lives |
| --- | --- | --- |
| A local application or test | [In-memory messaging](#quick-start) | One process and broker scope |
| Separate processes on one machine | [FileBroker](docs/runtime-guide.md#running-distributed-agents-from-this-checkout) | Shared local spool, with handlers in each process |
| Live requests across machines | [NATS worker and requester](docs/runtime-guide.md#try-a-worker-and-requester) with `.[nats]` | Shared transport, process-local calls and handlers |
| A result after disconnect or restart | [Durable exchange](docs/durable-exchange.md) or [workflow](docs/durable-runtime.md) with `.[durable]` | PostgreSQL receipts and committed progress |

[Multi-process NATS trial](docs/distributed-agents.md) · [Cross-host controls](docs/distributed-hardening.md) · [State durability](docs/state-durability.md) · [Worker pools](docs/agent-pools.md)

### Run a worker and a requester

Move the Quick Start into separate processes when you want independent worker lifetimes. For this exercise, install `python -m pip install -e '.[nats]'` in the checkout and provide a local NATS server executable. Use three POSIX terminals. Activate the same Python environment in the two application terminals.

| Terminal | Command | Expected behavior |
| --- | --- | --- |
| Broker | `nats-server -a 127.0.0.1 -p 4222` | Listen only on loopback. |
| Worker | `MAPLE_NATS_URL=nats://127.0.0.1:4222 python -m examples.distributed_agents worker` | Wait for `echo-worker ready`. |
| Caller | `MAPLE_NATS_URL=nats://127.0.0.1:4222 python -m examples.distributed_agents requester` | Print `echo-worker replied: Hello, MAPLE!`. |

Press Enter in the worker terminal, then stop the broker with Ctrl+C. If the request times out, check the broker address, worker ID and worker readiness first. A reply can arrive after the caller gives up. Avoid blindly resending an operation that changes state.

### Discovery and cross-host security

A worker advertises what it can do. For the PostgreSQL-backed registry, an active registration must be renewed. The scheduler can select a compatible worker while its registration is current. A registry entry, permission to contact the worker and a durable task claim answer different questions.

```mermaid
sequenceDiagram
    participant W as Worker
    participant R as Registry
    participant A as Sender
    participant N as Protected NATS channel
    W->>R: Register capability and renew lease
    A->>R: Resolve eligible destination
    R-->>A: Active route
    A->>N: Directed notification
    N->>W: Deliver to permitted subject
    Note over A,W: Check durable state separately for completion
```

The loopback example assumes trusted peers. Do not expose that listener on a network. For the [secure directed routing preview](docs/secure-routing.md), provision a dedicated trust domain, broker subject permissions, unique certificates and a PostgreSQL registry. Use the [mutual TLS channel](docs/secure-nats.md) and its explicit adapter. The ordinary NATS factory refuses unsupported security settings. Directed notifications in this preview have no automatic replay or delivery acknowledgment.

### Mailbox and federation

Inside a broker scope, a local ID can be enough. When two organizations exchange assignments, the receiving gateway also needs to know the trusted domain that owns the sending identity. The optional [Mailbox profile](docs/mailbox.md) separates a readable address from its wire representation.

```python
from maple.core.mailbox import AgentAddress

sender = AgentAddress.parse("research#AROORA.AI")
recipient = AgentAddress.parse("harabot#autonetes.ai")
envelope = {"mailbox": {
    "profile": "maple.mailbox/0.1",
    "from": sender.to_dict(),
    "to": recipient.to_dict(),
}}
assert envelope["mailbox"]["from"] == {"name": "research", "domain": "aroora.ai"}
assert sender.url_component() == "research%23aroora.ai"
print(envelope)
```

This constructs the address portion of an envelope and contacts no domain. Keep the inline JSON context, including reference descriptors, within **64 KiB**. Use external references for larger material. Only the compatibility adapter translates the legacy `research||aroora.ai` form for revision 3.

```mermaid
sequenceDiagram
    participant S as Sending gateway
    participant G as Receiving gateway
    participant I as Inbox store
    S->>G: Assignment with stable message ID
    G->>G: Check authenticated domain and context
    G->>I: Commit message, duplicate key and receipt
    I-->>G: Stored receipt
    G-->>S: Delivery acknowledgment
    opt Acknowledgment lost
        S->>G: Retry identical assignment
        G-->>S: Return stored acknowledgment
    end
    G-->>S: Task result when finished
```

The host must authenticate explicitly trusted domains and persist receipts before acknowledging. Duplicate suppression makes repeated delivery safe at the inbox boundary. A downstream service still needs its own protection against duplicate updates. The profile leaves AgentInbox and WorkBox applications unchanged.

### Durable workflows

The same design applies to an invoice. Validate the inputs before requesting approval. Keep the decision tied to the exact proposal. If an external call loses its response, inspect the effect record before another attempt.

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

### Rehearse a worker crash

Return to the support ticket. A reviewer has approved the response. A worker sends it and the ticket service records it. The worker exits before it can record success in PostgreSQL. The database now knows that an attempt began, but the ticket service is the only place that can confirm the outcome.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as PostgreSQL
    participant W as First worker
    participant T as Ticket service
    participant R as Replacement
    C->>P: Submit with stable request key
    P-->>C: Return run receipt
    W->>P: Claim approved task and record intent
    W->>T: Attempt update
    T->>T: Commit update
    Note over W,P: Worker exits before recording success
    R->>P: Inspect recoverable work after lease expiry
    alt Service remembers effect keys
        R->>T: Repeat with the same key
        T-->>R: Return existing update ID
        R->>P: Commit success
    else Service cannot deduplicate
        R->>P: Mark for reconciliation
    end
    C->>P: Read outcome using receipt
```

Try both outcomes on a private Unix development machine. Use Python 3.11+ as an unprivileged user with trusted PostgreSQL 17 binaries (`initdb`, `pg_ctl` and `postgres`) first on PATH. The [Harness drill](docs/harness.md#exercise-recovery) creates a disposable database and a separate synthetic ticket service. It stops the database and retains the private lab directory.

```sh
python -m pip install -e '.[durable]'
maple harness drill
```

Check `passed` and compare the two records. The difference between **calls** and **updates** is the point of the exercise.

| Service behavior | Calls | Updates | Expected state | Next decision |
| --- | ---: | ---: | --- | --- |
| Remembers an effect key | 2 | 1 | `succeeded` | Read the original receipt. |
| Cannot deduplicate a second call | 1 | 1 | `needs_reconciliation` | Keep retries stopped and inspect independent evidence. |

A request key protects a submission. A lease coordinates workers. An effect key protects a particular external operation only if the receiving service honors it. These mechanisms solve different failure modes. Keep the workspace, run ID, approved revision and provider receipt together when [reconciling a disputed update](docs/reconcile.md).

### Scale from a worker to a pool

A [persistent pool](docs/agent-pools.md) keeps handlers ready between requests. Each process hosts 1–32 slots. Each slot registers its capability, claims eligible tasks and renews its lease. Multiple processes can share one PostgreSQL authority. A process restart loses Python objects. Committed tasks and results remain available.

```mermaid
flowchart TB
    Client[Submitter] --> DB[(PostgreSQL workspace)]
    Reviewer[Independent reviewer] --> DB
    DB <-->|Claims and renewals| A[Pool on host A]
    DB <-->|Claims and renewals| B[Pool on host B]
    A --> T[Keyed test service]
    B --> T
    DB --> Reader[Read-only reporting role]
    Reader --> UI[Management Studio]
```

1. Pin the workflow version and deploy compatible handlers to eligible workers. No Python code travels with the submitted request.
2. Give submitters, reviewers, workers and reporting clients distinct database logins and narrow workspace grants. Keep the schema owner out of application processes.
3. Start with a small slot count. Measure claim latency, task duration, queue growth and database sessions. Set `connection_limit` on `run_pool` only after reviewing [connection sizing](docs/capacity.md).
4. Stop one disposable worker. Verify lease recovery, the final receipt and the external update count independently. Follow the [pool trial](docs/pool-trial.md) before trying [separate hosts](docs/site-qualification.md).

Choose the [static workflow compiler](docs/durable-graph.md) for vetted pure stages, [conditional workflows](docs/conditional-workflows.md) for data-dependent routing and the separate [distributed guardrail backend](docs/distributed-guardrails.md) for guarded transitions. A local approval object cannot be shared by copying it to another host.

### Resume, replay or branch?

| Question | Operation | What runs again? |
| --- | --- | --- |
| Can a paused graph continue? | [Resume the checkpoint](#put-a-human-in-the-loop) with a matching decision | The next eligible graph steps |
| Did a worker finish before the caller disconnected? | [Read the durable receipt](#durable-workflows) | Reading a committed result performs no new work |
| What if a tool changed an external system before a crash? | [Reconcile the outcome](#rehearse-a-worker-crash) | Check the external record before authorizing any retry |
| What did the agent know at this point? | [Replay a saved frame](docs/time-travel.md#python-api) | No handler or model call |
| What would a different strategy have chosen? | [Fork a synthetic run](docs/time-travel.md) | Only the steps after the selected checkpoint, using offline handlers |

### Replay a checkpoint and try another decision

Suppose the value agent recommended a $900 supplier with six-day delivery. What would a speed-first agent have selected from the same offers? Open [Time Travel](docs/time-travel.md) in a private terminal with the durable and security extras, Python 3.11+ and PostgreSQL 17 on PATH.

```sh
python -m tests.time_travel_lab
```

Use the printed URL and key. Select the offers checkpoint and create a branch with the speed agent. Studio compares the original with a $1,100 alternative that arrives three days sooner. Recorded steps are reused. The branch needs fresh review. No order is sent.

```mermaid
flowchart LR
    A[Request] --> B[Recorded offers]
    B --> C[Value agent] --> D[Alder · six days]
    B --> E[Speed agent] --> F[Birch · three days]
    D --> G[Compare in Studio]
    F --> G
```

![Studio comparing Alder and Birch after branching from recorded offers](docs/qa/time-travel.png)

Studio supports a fixed offline scenario. The [WorkflowTimeline Python guide](docs/workflow-time-travel.md) shows how to register a trusted workflow, fork a checkpoint, change models, answer an interruption and compare results. A shared PostgreSQL journal supports sanitized imports, holds and reversible archival. Use ordinary durable recovery to continue interrupted production work. See the [Python API and limits](docs/time-travel.md#python-api).

## Integrations

MAPLE Workspace, Bot and Web give users ways to interact with agents. Connect governs calls to configured systems. Protocol adapters translate between MAPLE and other runtimes. Pick the boundary that matches the application you already have.

### Bring the workflow into an application

For the ticket example, the support agent needs approved text, the reviewer needs a place to inspect a proposed response and the host needs a controlled way to call an external service.

```mermaid
flowchart TD
    User[User question] --> Bot[Bot lookup]
    Corpus[Approved local documents] --> Bot
    Bot --> Q[Quoted passage and source]
    Browser[Web application] --> W[Browser workers]
    W --> B[Local result and trace]
    W -. Explicit pairing .-> G[Loopback gateway]
    G --> Host[Python host]
    Q -. Host integration .-> Host
    Host --> C[Connect permission check]
    C -->|Allowed| Tool[Configured handler]
    C -->|Refused| Audit[Audit outcome]
    Tool --> Audit
```

### MAPLE Workspace

[Try the author and reviewer walkthrough](#review-a-support-reply). Authors see the source and can edit a draft. Reviewers see submitted revisions. Studio gives operators a separate view of activity and incidents.

![Reviewer checking the source and the exact password reset reply before deciding](docs/qa/workspace.png)

### Connect an agent to your UI

The [single-gateway preview](docs/workspace.md#private-interaction-contract) implements a subset of [AG-UI over HTTP and server-sent events](https://docs.ag-ui.com/spec/1.0/basic/transports/http-sse). The browser follows the answer as it streams. A separate decision endpoint handles review.

```mermaid
sequenceDiagram
    participant A as Author UI
    participant W as Workspace
    participant R as Reviewer UI
    A->>W: POST /turn with thread, run and question
    W-->>A: RUN_STARTED and handbook tool events
    W-->>A: Text deltas, STATE_SNAPSHOT and RUN_FINISHED
    A->>W: POST /decision to submit a revision
    R->>W: POST /state to read pending work
    R->>W: POST /decision with revision and decision
    A->>W: POST /state
    W-->>A: Updated status and receipt on approval
```

- **Stream text.** Use `POST /agent` for assistant text or `POST /turn` to include the handbook lookup and draft snapshot. The client supplies one question. The host chooses the tool.
- **Recover a disconnected view.** An exact replay returns the original run snapshot. Read `POST /state` for the latest revision before submitting or reviewing. A finished stream does not authorize delivery.
- **Build on the enterprise lab.** Its [browser SDK 1.0.0](docs/workspace-sdk.md) is a same-origin ES module. See the [application source](apps/maple-workspace/enterprise.js) and [streaming example](docs/workspace-sdk.md#stream-a-runtime-turn). No npm package is required.

### From a local review to a team

**Try a review across two processes.** In the [Workspace team lab](docs/workspace-team.md), Alice drafts a reply on one gateway and Robin reviews it on another. Both see the same decision after a restart. A separate Studio operator can check latency, model usage and estimated cost without seeing the conversation. The lab uses local PostgreSQL and synthetic identities. Qwen is optional.

<details>
<summary><strong>See the operator view of a two-gateway review</strong></summary>

![Studio showing two Qwen turns followed by submission and approval](docs/qa/workspace48.png)

</details>

**Investigate a question with three specialists.** The [Enterprise Workspace lab](docs/workspace-enterprise.md) routes a question to the handbook, a text attachment or a permitted local MCP inventory tool. A researcher retrieves evidence and an evaluator checks the draft before it reaches a human reviewer. Search earlier turns, inspect each handoff and restore archived conversations. Studio lets a separately authorized operator set synthetic token and cost limits.

With Python 3.11+, the durable and security extras and PostgreSQL 17 tools on PATH, run the following as an unprivileged user in a private terminal.

```sh
python -m tests.workspace_enterprise_lab
```

<details>
<summary><strong>See the specialist checks on a draft</strong></summary>

![Workspace showing a returns question, editable answer and three specialist checks](docs/qa/workspace50-enterprise.png)

</details>

The disposable launcher uses synthetic keys. The [local SSO guide](docs/workspace-enterprise.md#use-local-sso) explains how to bind the two gateways to a pinned OIDC provider. The [browser SDK 1.0.0](docs/workspace-sdk.md) provides a same-origin client and an interactive results component. This lab uses deterministic agents. No external accounts, real billing or delivery are required.



**Watch agents work and recover an interrupted request.** Run `python -m tests.workspace_runtime_lab` with the same prerequisites. Two local gateways share PostgreSQL with three separate worker processes. Ask a handbook question, expand **Run events**, then review the saved answer through the other gateway. The [runtime guide](docs/workspace-runtime.md) covers worker restarts, author-only recovery and what to do when a model call has an uncertain outcome.

**Investigate a blocked request.** In the [private incident lab](docs/workspace-operations.md), inspect the actual workflow, export its stages as Mermaid and close a failed reservation with a separate operator key. The durable failure stays visible. Both gateways refuse replay of the closed ID.

| Local exercise | What to verify |
|---|---|
| [Route a question and recall the topic](docs/workspace-routes.md) | A fresh caller can follow up on the same tenant and thread. A different scope cannot recall that topic. |
| [Compare handbook answers](docs/workspace-quality.md) | A rewrite can cite the right article and still give the wrong deadline. |
| [Scale worker processes](docs/workspace-scale.md) | Compare one and two workers per stage with identical questions, cross-gateway replay and separate tenant totals. |

The [capability audit](docs/capability-audit-51-57.md) maps the ecosystem to its implementation, tests and remaining qualification work. These tools run locally with synthetic data. The browser SDK remains unpublished at 1.0.0.

### MAPLE Bot

Bot answers from documents you select. Start with the bundled returns policy. Run these commands from the repository root with your development environment active.

```sh
python -m pip install ./apps/maple-bot
maple-bot --demo --ask "What is the returns policy?"
```

Look for a passage about returning unused items within 30 days and a filename with line numbers. Ask about a topic outside the sample and inspect the miss. A quote lets a human check the source. It does not establish that the source is current or that a reader is authorized to see it.

Use the [Bot guide](apps/maple-bot/README.md) to choose files, understand matching and record optional Observe events. Curate a separate collection for each audience. Keep private material out of a public widget.

### MAPLE Web

Use the [private Web Network lab](apps/maple-web/NETWORK-LAB.md) to design a browser workflow, recover saved steps and hand off work to another browser. A local operator advances the simulated worker. A separate reviewer controls release of the agent output. Federation and scheduling are simulated.

The browser example demonstrates parallel work. Three workers inspect price, delivery and approval independently. Their combined result determines whether an offer qualifies. No order is placed.

With Node.js 22+, npm and a browser that supports module workers, open a separate terminal at the repository root. Use a fresh copy of the app if you need to preserve an existing dependency directory.

```sh
cd apps/maple-web
npm ci --ignore-scripts
npm start
```

Open [the local comparison](http://127.0.0.1:4173/). At a $5,000 budget and seven days, Northstar Supply wins. Change delivery to 12 days and run again. Apex Industrial wins. Reduce the budget to $3,800 and run once more. **No match** is the correct result. Check the evaluation in MAPLE Observe, then stop the server with Ctrl+C.

| Build next | How it works | Guide |
| --- | --- | --- |
| Review a run across tabs | Queue a synthetic workflow, approve its exact checkpoint, fork an alternative and inspect local workers in Studio. | [Web Fleet lab](apps/maple-web/FLEET.md) |
| Operate a signed browser desk | Verify the static build, select an upgrade and restore the previous version. | [Local rollback](apps/maple-web/FLEET.md#roll-back-a-signed-network-desk) |
| Embed a worker in a site | Register trusted modules, validate inputs and exchange structured packets. | [Web SDK](apps/maple-web/PLATFORM.md) |
| Compose a browser network | Define routes, parallel branches and supervisor decisions. Build and verify a static site. | [Networks and deployment](apps/maple-web/NETWORKS.md) |
| Pair with a local service | A loopback gateway mediates permitted requests. Keep provider secrets on the host. | [Connected runtime](apps/maple-web/CONNECTED.md) |
| Submit work and reconnect | Store the browser submission and receipt locally. Reopen and sync to check server work. | [Durable jobs](apps/maple-web/README.md#submit-work-to-core) |
| Inspect a page | The extension reads structured offers on the exact demo after a user gesture. A separate preview and confirmation allow one limits change within 30 seconds. | [Extension boundaries](apps/maple-web/README.md#change-the-limits-once) |

### MAPLE Connect

An operation name identifies what an agent wants to do. The host chooses the implementation, binds it to an actor and tenant, supplies credentials where needed and enforces grants. A catalog entry alone gives the agent no access.

Try a read before configuring a write. This POSIX example creates a temporary synthetic inventory. Keep the directory private if you retain the history.

```sh
(
    set -e
    umask 077
    work=$(mktemp -d) || exit 1
    python -m maple.connect init "$work/desk"
    python -m maple.connect call "$work/desk" inventory.lookup A1
    python -m maple.connect history "$work/desk"
)
```

The lookup returns item `A1`, a bolt with quantity 24. Find the request ID in history and match the start to the outcome. Run `python -m maple.connect inventory` for all **195 built-in operation contracts**. Several operations can refer to one service.

<details>
<summary><strong>Browse all 195 operation contracts by family</strong></summary>

| Family | Count | Scope and instructions |
| --- | ---: | --- |
| Local data | 3 | [CSV, JSON and SQLite lookups](docs/connect.md) |
| Messaging | 17 | [Approved outbound notifications, email, chat, WhatsApp and Telegram](docs/connect-phase2.md) |
| Engineering | 25 | [Developer and operations status checks](docs/connect-phase3.md) |
| Data and cloud | 50 | [Metadata inspection without reading rows or object contents](docs/connect-phase4.md) |
| Business | 50 | [CRM, ERP and finance metadata](docs/connect-phase5.md) |
| Workplace | 50 | [Collaboration, productivity, HR and IT requests](docs/connect-phase6.md) |

</details>

For one process, configure [grants, health, pausing and credential refresh](docs/connect-phase7.md). When workers share quotas and revocation state, use [distributed controls](docs/connect-phase8.md). The [regional operations preview](docs/connect-phase9.md) adds routing, a role-based console and a release catalog. Database failover remains an operator responsibility. Start with [nine offline qualification checks](docs/connect-qualification.md) before connecting a live handler.

### Protocol and framework adapters

Use a [Python adapter](maple/adapters/) when another framework owns part of the conversation. Choose Connect when the host needs to authorize a specific operation. These are different integration points. The ten adapters below are separate from the 195 built-in Connect operations.

<details>
<summary><strong>Browse the ten Python adapters and their limits</strong></summary>

| Adapter | Module | Boundary |
| --- | --- | --- |
| Google A2A | [`a2a_adapter.py`](maple/adapters/a2a_adapter.py) | Message and agent-card translation through the optional HTTP adapter. |
| MCP | [`mcp_adapter.py`](maple/adapters/mcp_adapter.py) | Bounded Streamable HTTP initialization, live tool discovery, JSON-RPC calls, namespacing, and approval-aware registration. |
| FIPA ACL | [`fipa_acl_adapter.py`](maple/adapters/fipa_acl_adapter.py) | Performative and message translation. |
| AutoGen | [`autogen_adapter.py`](maple/adapters/autogen_adapter.py) | Compatibility wrapper for participants and group chats. |
| CrewAI | [`crewai_adapter.py`](maple/adapters/crewai_adapter.py) | Compatibility wrapper for crews and tasks. |
| LangGraph | [`langgraph_adapter.py`](maple/adapters/langgraph_adapter.py) | MAPLE-backed graph state and node integration. |
| OpenAI SDK | [`openai_sdk_adapter.py`](maple/adapters/openai_sdk_adapter.py) | OpenAI-compatible message and tool format translation. |
| IBM ACP | [`acp_adapter.py`](maple/adapters/acp_adapter.py) | ACP message and capability translation. |
| Doctrine | [`doctrine_adapter.py`](maple/adapters/doctrine_adapter.py) | Typed work packages, gate results and references to hashed artifacts. |
| S2.dev | [`s2_adapter.py`](maple/adapters/s2_adapter.py) | Optional durable stream and state backend integration. |

</details>

## Observe and evaluation

Follow a run from [agent and workflow events](docs/observe.md) to evaluation outcomes, latency, token usage and estimated cost. Use [AI controls](docs/observe-ai-controls.md) for signed comparisons, replay and shared budgets. Synthetic charges are illustrative. Reconcile real usage with provider records.

### Read the evidence for one ticket

A successful workflow can still produce the wrong answer. A correct answer can still use an unauthorized tool. Read the receipt, the evaluation and the cost record together. They measure different things.

```mermaid
flowchart LR
    A[Agent and tools] --> T[Events with trace IDs]
    W[Workflow steps] --> T
    M[Model usage] --> T
    T --> L[(Tenant ledger)]
    E[Evaluation cases] --> L
    L --> R[Local reports]
    L --> S[Studio investigation]
    P[(Durable receipts)] --> S
```

| Question | Evidence to inspect | How to reproduce |
| --- | --- | --- |
| Did the agent answer correctly? | Golden output, schema, required citations, retrieval quality and attempted tool order. | [Evaluation recipes](docs/runtime-guide.md#retrieval-events-and-evaluation) |
| Did the workflow take the intended path? | Attempted and committed edges, decisions, interruptions, retries and the final checkpoint. | [Guarded simulation](docs/guardrail-integrations.md) |
| Can several workers evaluate the same release? | The private distributed evaluator schedules 1–256 synthetic cases and returns a pass flag per case. | [Distributed evaluation](docs/durable-evaluation.md) |
| What changed after a release? | Compare matching windows, workload, pass rate, latency distribution, error count and missing coverage. | [Historical trends](docs/studio-29.md#historical-evidence) |
| What did it cost? | Prompt and completion tokens, model, rate ID, priced subtotal, unpriced observations and unresolved usage. | [Spend and regression controls](docs/observe-ai-controls.md) |
| Did a collector miss events? | Check producer sequence, acknowledgments and remaining outbox entries for each destination. | [Distributed monitoring](docs/distributed-monitoring.md) · [Collector repair](apps/maple-web/RESILIENCE.md) |

On a private POSIX host with Core and Bot installed, generate a synthetic tenant report. Open the resulting HTML file locally. The command uses a fresh directory so repeated runs do not mix populations.

```sh
(
    set -e
    umask 077
    work=$(mktemp -d) || exit 1
    maple-observe --db "$work/demo.db" --tenant demo demo
    maple-observe --db "$work/demo.db" --tenant demo trace demo-12
    maple-observe --db "$work/demo.db" --tenant demo report --format html > "$work/report.html"
    printf '%s\n' "$work/report.html"
)
```

Read the printed trace for `demo-12`. The workflow reports `ok`, yet the `lookup` tool reports `error`. The model took 360 ms and the evaluation scored 8,500 basis points (85%). Check the tool error before deciding whether this result is acceptable. The HTML report summarizes the tenant across runs.

A missing token count is unknown. A priced subtotal excludes events without a rate. Use opaque IDs and keep customer text, prompts and credentials out of identifiers and logs. The local ledger needs filesystem protection. For a larger installation, review [signed event exchange](docs/observe.md), [browser reporting](apps/maple-web/ENTERPRISE.md) and [incident operations](apps/maple-web/OPERATIONS.md).

## Management Studio

Use the [Studio sidebar](docs/management-studio.md#navigate-by-task) to search 59 destinations in ten groups. Build workflows, follow their execution and inspect results under Quality. Governance keeps human decisions and audit evidence together. In [Build → Agents](docs/studio-managed-agents.md), version an agent, [preview and run saved test cases](docs/studio-agent-builder.md), test its bindings and promote an independently approved revision to an isolated offline release. In [Agent Playground](docs/studio-playground.md), compare versions on the same topic and inspect how temporary tool or model settings affect the saved suite. The [page-by-page guide](docs/studio-actions.md) covers each task and its expected result. Try changing worker capacity, advancing a virtual schedule and reviewing assignments in the disposable lab.

Open **[Ecosystem](docs/studio-ecosystem.md)** to find 50 functional areas, see which ones your role can open and find their standalone entry points. In the disposable lab, build an agent, run it against synthetic evidence, evaluate its answer and test a reversible offline deployment from Studio or the authenticated CLI.

[Studio](docs/management-studio.md) is an internal browser console. In the unified lab or persistent local launcher, [select a project](docs/studio-projects.md) under the logo to manage organizations, switch environments, grant reviewer access and share templates. Business data stays read-only in the persistent project launcher. The single-project server retains its fixed scope. Search for an agent, open its assigned runs and inspect the task behind an incident. In [Workbench](docs/studio-workbench.md), compare evaluations, examine Connect permissions and review recovery evidence.

[![Studio workspace overview with the task sidebar and recent workflows](docs/qa/studio-actions-light.png)](docs/studio-actions.md)

For the [review lab](docs/studio-pilot.md), use a private unprivileged POSIX account, Python 3.12 and PostgreSQL 17 tools on your PATH. From the checkout with the virtual environment active, run

```sh
python -m pip install -e '.[durable,security]'
python -m tests.studio_lab --submissions
```

Keep the terminal private and open. Each role gets its own loopback URL and session key. Open the two roles in separate browser profiles. Give the separate approval key only to the reviewer. Press Enter in the terminal to end the lab.

The reviewer checks the exact draft before approving or rejecting it. The disposable lab runs fixed synthetic handlers only. Optional decision receipts preserve review evidence. Restarting discards live execution state. Production workflow writes and uncertain effects stay blocked.

[Capability inventory](docs/studio-capabilities.md) · [Light theme](docs/qa/studio-capabilities-light.png) · [Dark theme](docs/qa/studio-capabilities-dark.png) · [Operator reference](docs/runtime-guide.md#management-studio)

<details>
<summary><strong>Walk through an incident and inspect the evidence</strong></summary>

### Investigate a run in Studio

1. In **Capabilities**, locate the relevant workspace view. In **Agents**, select an agent and open **Assigned runs**. Use the run ID to distinguish repeated executions of the same workflow.
2. In **Timeline**, open task details. Match the workflow version, task generation, assigned agent and trace. Check the evaluation even when execution completed successfully.
3. In **Incidents**, identify whether the run is waiting for approval, failed or has an uncertain external effect. For an uncertain update, preserve its identifiers and obtain independent confirmation before retry.
4. In **Operations**, check source availability before interpreting counts. A working source that returns zero is different from an unavailable source. Use **Switch theme** to change contrast and read the status label alongside its color.

Studio exposes different capabilities depending on which data sources and lab profile the operator enabled. For example, the [workbench exercise](docs/studio-evidence.md#reproduce-locally) and the [workflow submission exercise](docs/studio-29.md#synthetic-human-review) use different launcher options. Run one disposable profile at a time.

```mermaid
sequenceDiagram
    participant A as Author
    participant L as Disposable Studio lab
    participant R as Reviewer
    participant D as Optional private archive
    A->>L: Submit exact draft
    R->>L: Inspect proposal and decide with separate key
    L->>L: Verify role, scope, digest and policy
    opt Archive enabled
        L->>D: Persist redacted decision
    end
    alt Decision accepted and required storage succeeded
        L->>L: Consume approval and run fixed handlers
        L-->>A: Show execution result
    else Rejected or unresolved
        L-->>A: Keep execution blocked
    end
```

| Operator task | How Studio handles it | Guide |
| --- | --- | --- |
| Manage access | Separate directory administration, session identity, scoped permissions and policy review. | [Directory](docs/studio-directory.md) · [Identity](docs/studio-identity.md) · [Hardening](docs/studio-hardening.md) |
| Review proposals | Check an exact version with independent reviewers. Access-policy approval and workflow approval require separate authority. | [Policy console](docs/governance-ops.md) · [Workflow rehearsal](docs/studio-pilot.md) |
| Inspect integrations | View Evals, Observe, Connect, Bot, browser reports, mailbox checks and graph validation where enabled. | [Workbench](docs/studio-workbench.md) · [Application coverage](docs/studio-app-coverage.md) |
| Inspect extensions | Check the skill owner, hook, permissions, connector version and approval. Credential lifecycle changes are limited to synthetic lab connectors. | [Governance lab](docs/studio-governance.md) · [Extension checks](docs/studio-29.md#extension-review) |
| Investigate incidents | Correlate workflow history and operations with recovery evidence. Check stale snapshots and incomplete sources. | [Operations](docs/studio-operations.md) · [Incident details](docs/studio-29.md#investigation) |
| Rehearse fleet changes | Follow isolated controller reports, scheduling, recovery and multi-site exercises. | [Control Center](docs/studio-control.md) · [Distributed reporting](docs/studio-distributed.md) · [Recovery](docs/studio-recovery.md) |

</details>

### Choose a Studio profile

Start from the same prerequisites as the submissions exercise. Stop the previous launcher before switching. Run `python -m tests.studio_lab` with one option from the table. Each profile creates its own disposable data. Keep printed URLs, session keys and enrollment material private.

| Option | What to try | What to check |
| --- | --- | --- |
| No option | [Two-person policy review](docs/management-studio.md) | A separate reviewer publishes the exact proposed revision. |
| `--local` | [Password and authenticator sign-in](docs/studio-identity.md) | Expiration and revocation. An OIDC provider needs separate configuration. |
| `--directory` | [Organizations, teams, roles and users](docs/studio-directory.md) | Access changes and security history. The optional SCIM support covers a subset of Users and Groups. |
| `--shared` | [PostgreSQL-backed access review](docs/studio-hardening.md) | Independent grant decisions, revocation and retention. |
| `--native` | [Relational directory recovery](docs/studio-resilience.md) | Time-limited emergency access, audit export and key rotation. |
| `--workbench` | [Comparison, graph builder and evaluation evidence](docs/studio-evidence.md) | Window coverage, two-worker receipts and graph export. |
| `--workflow-review` | [Workflow approval queue](docs/studio-workbench.md) | A distinct workflow credential gates the synthetic review. |
| `--submissions` | [Draft to execution](docs/studio-pilot.md) | Withdrawal, rejection, approval and decision recovery after a lost response. |

The separate [Time Travel debugger](docs/time-travel.md) shows the recorded and branched states of a synthetic run. Start it with `python -m tests.time_travel_lab`.

The [Control Center](docs/studio-control.md) compares up to eight clusters. It tracks error budgets and costs, retains incident history and exports a notification outbox. For reports that must continue when the browser closes, use the separate [fleet collector](docs/studio-distributed.md). Check delivery receipts, retries and quarantine independently of the dashboard.

## Deployment guide

[Local setup](#1-local-development) · [Multiple hosts](#2-multi-process-and-multi-host-runtime) · [Containers and Kubernetes](#3-docker-and-local-kubernetes-qualification) · [Security](#4-secure-and-operate-the-deployment) · [Recovery](#5-back-up-upgrade-and-recover)

Choose the smallest deployment that meets the failure requirement. If the only question is whether one handler can call another, start in memory. If a caller must retrieve yesterday’s result, choose durable storage even on one host. Add a broker when the application also needs live messages.

```mermaid
flowchart TD
    Start[Choose a deployment] --> Persist{Must work survive process loss?}
    Persist -->|Yes| PG[PostgreSQL authority and workers]
    Persist -->|No| Live{Where do agents run?}
    Live -->|One process| Memory[In-memory broker]
    Live -->|One machine| File[Local file spool]
    Live -->|Multiple hosts| NATS[Protected messaging]
    PG -. Optional live notices .-> NATS
    PG --> Read[Scoped reporting account]
    Read --> Studio[Private Studio session]
```

### 1. Local development

Use [Installation](#installation) and [Quick Start](#quick-start) for the base runtime. Add only the dependencies for the exercise you need. Extras below refer to the current checkout. Keep keys and deployment settings outside source control.

| Goal | Install or launch | Verify before continuing |
| --- | --- | --- |
| Private Workspace | `python -m tools.workspace` after installing Core | Submit and reject a draft, then approve the revised text. |
| Three-worker Workspace | [Runtime lab](docs/workspace-runtime.md) with PostgreSQL 17 | Open the same conversation on two gateways and verify the approval receipt. |
| Time Travel | [Debugger lab](docs/time-travel.md) with PostgreSQL 17 | Compare a branch with the original, then stop the disposable database. |
| Core service in your application | `python -m pip install -e .` | Doctor returns ready and the echo example returns the intended sender. |
| Model-backed agent | `python -m pip install -e '.[llm]'` | Register a local tool, set a bounded budget and test a refusal before supplying provider access. |
| Local Bot | `python -m pip install ./apps/maple-bot` after Core | Confirm a cited answer and a miss. |
| Web application | [Node setup](#maple-web) and [static network guide](apps/maple-web/NETWORKS.md) | Check the bundle on a trusted origin, worker isolation, cancellation and export behavior. |
| Studio | [Private launcher](#management-studio) with PostgreSQL 17 tools | Confirm scope, role separation, session shutdown and handling of uncertain outcomes. |

### 2. Multi-process and multi-host runtime

For a shared machine, use [FileBroker](docs/adr/167-file-broker-multi-process-on-one-host.md) only with a private local spool. For live messaging across machines, work through the [loopback NATS exchange](#run-a-worker-and-a-requester) first. Replace loopback test settings with authenticated, encrypted connections, restricted subjects and unique peer identities for a site trial.

For recoverable work, separate the client, database and worker roles. NATS is optional. Use disposable environments for the following sequence.

| Step | Procedure | Evidence to retain |
| --- | --- | --- |
| Prepare | Check pinned versions, host identities, database roles, limits and stop conditions with [site preflight](docs/site-preflight.md). | Record the revision and which host owns each role. |
| Provision | Install the [durable schema and scoped grants](docs/durable-runtime.md) using a dedicated owner. Deploy handlers matching the pinned definitions. | Separate submitter, approver, reporting and worker identities. |
| Exchange | Follow the [request and reply trial](docs/site-exchange.md), then [one synthetic workflow](docs/site-workflow.md). | Preserve the original receipt, workspace, expected producer and final result. |
| Scale | Run [persistent pools](docs/agent-pools.md) under resource limits and test [fleet rotation](docs/fleet-rotation.md). | Check registrations, queue age, renewal failures and database saturation. |
| Interrupt | Stop only a disposable worker and inspect recovery with the [three-host kit](docs/site-qualification.md). | Match the independent receipt and count external effects. A registration label alone cannot prove host separation. |

### 3. Docker and local Kubernetes qualification

The [installation workflow](.github/workflows/durable.yml) tests a **short-lived Core job**. It builds a wheel, verifies evidence and checks that the same two-step graph runs in a network-disabled Docker container and a restricted Job on a local kind cluster.

```mermaid
flowchart LR
    Src[Source revision] --> Wheel[Build and verify wheel]
    Wheel --> Image[Build local image]
    Image --> Docker[Docker offline run]
    Image --> Kind[Import into kind]
    Kind --> Job[Restricted Job]
    Docker --> Compare{Reports identical?}
    Job --> Compare
    Compare -->|Yes| Pass[Installation check passed]
    Compare -->|No| Fail[Investigate environment or build]
```

1. Read the [installed Core procedure](docs/enterprise-verification.md#installed-core--33-and-42) and [build evidence guide](docs/evidence-verification.md). Use a disposable Linux runner with the workflow’s pinned inputs.
2. Inspect the [installer](tests/installation/qualify.sh) and [Job manifest](tests/installation/job.json). The Job uses a non-root user, read-only root filesystem, resource bounds, no service account token and no workload image pull.
3. Require matching doctor and graph reports. Only Docker disables networking in this trial. Validate network policy separately for any target cluster.

This exercise ends when the Job exits. A continuously available deployment still needs an operator-owned database, worker lifecycle management, secret delivery, network isolation, backups, monitoring and a rehearsed recovery procedure. No public endpoint or managed cloud service is created by this check.

## Enterprise engineering

Before admitting live work, assign an owner to each control, identify the evidence that demonstrates it works and test what happens when it fails. The following steps continue the deployment guide.

### 4. Secure and operate the deployment

| Control | How to apply it | Guide |
| --- | --- | --- |
| Authentication | Bind enterprise access tokens to verified client certificates. Configure issuer, directory and tenant in the host. The generic local authentication manager has separate support limits. | [Enterprise identity](docs/enterprise-identity.md) · [Local limitations](docs/runtime-guide.md#explicit-release-boundaries) |
| Authorization and audit | Require route permissions, role and classification checks, an independent reviewer and a scoped audit journal. | [Governance](docs/governance.md) · [Distributed control preview](docs/control-plane.md) · [Audit archive](docs/audit-archive.md) |
| Input and error handling | Bound payloads and media types, validate typed results and handle refusal, timeout and unknown outcomes separately. | [HTTP contracts](docs/request-contracts.md) · [Error recipes](docs/runtime-guide.md#typed-failures-and-resource-budgets) |
| Rate limiting and capacity | Opt into request admission, shared quotas, concurrent tenant cost ceilings and worker session caps. Set deadlines on the underlying calls. | [Enterprise operations](docs/enterprise-operations.md) · [Sizing](docs/capacity.md) |
| Reliability | Use bounded retries for safe work, circuit breakers, health checks and graceful drain. Verify ownership before committing a transition. | [Runtime resilience](docs/resilience.md) · [Worker lifecycle](docs/studio-lifecycle.md) |
| Storage and migration | Inventory SQLite and PostgreSQL stores, check schema compatibility and retain a restorable baseline before changing versions. | [Store inventory](docs/persistence-inventory.md) · [Migration procedures](docs/persistence.md) |
| Secrets and supply chain | Resolve secrets through the host, rotate credentials, inspect dependencies and verify the build against independently retained evidence. | [Connector controls](docs/connect-phase8.md) · [Supply chain](docs/supply-chain.md) |
| Performance | Compare latency percentiles, throughput, CPU, memory and failure counts using matched workloads and environments. | [Benchmark procedure](docs/workflow-benchmarks.md) · [Engineering checks](docs/engineering-gates.md) |

### 5. Back up, upgrade and recover

A database backup can pass its integrity checks and still be older than the last receipt a client holds. Preserve independent evidence of acknowledged work outside the database failure domain.

1. **Before an upgrade**, record active versions, pending work, approvals, leases and outstanding effect keys. Test restoration in isolation. Follow the [graph upgrade check](docs/graph-qualification.md).
2. **During rollout**, admit compatible workers gradually and verify that old receipts remain readable. If compatibility fails, stop new admissions and use the [worker rollback rehearsal](docs/rollback-rehearsal.md) to check the prior build against the current schema.
3. **After a writer failure**, suspend dispatch and external effects. Require independent exclusion of the former writer, verified replay position and matched receipts before any promotion. The [controlled failover drill](docs/automatic-failover.md) is a lab exercise.
4. **Before resuming**, compare [restore evidence](docs/restore-evidence.md) including guarded graph plans, checkpoints and audit events, with client acknowledgments and provider records. Isolate missing or disputed updates for [reconciliation](docs/enterprise-reconciliation.md). Record elapsed recovery time and any lost acknowledged work.

Use [recovery assurance](docs/recovery-assurance.md) for synthetic failure scenarios. A successful local rehearsal cannot establish regional recovery objectives or prove the behavior of another storage system.

### Enterprise qualification

Run `python -m tools.enterprise_qualification` in a development checkout with the test dependencies installed. Three fresh interpreters each run 20 iterations of delivery, review, lifecycle and quality checks. Look for `"passed": true` and `"completed_batches": 3`. The report always keeps `"release_ready": false`.

| Decision | Evidence |
| --- | --- |
| What can we reproduce locally? | [Phase 30–45 coverage and open gates](docs/enterprise-30-45.md) · [Phase 45 results](docs/qa/enterprise-qualification.md) |
| Can we install, restore and recover? | [Operational checks](docs/enterprise-verification.md) · [Three-host pool trial](docs/qa/three-host-pools.md) |
| How should we measure performance? | [Workflow benchmarks](docs/workflow-benchmarks.md) · [Supervised Studio pilot](docs/studio-pilot.md) |
| How do we check a build? | [Evidence verification](docs/evidence-verification.md) · [Release history](CHANGELOG.md) |

Production deployment, cross-host recovery under target conditions, independent assessment, representative benchmarks, the deferred 24-hour soak, operational sign-off and human release approval remain separate gates.

## Ecosystem comparisons

### Find a familiar workflow

Use these categories to locate the part of MAPLE worth evaluating. Each row names a common use case. It makes no claim of API compatibility, feature parity or equivalent production performance.

| Market category | Familiar tools | MAPLE starting point |
|---|---|---|
| Collaborative agent workspace | [OpenBot](https://github.com/CopilotKit/OpenBot) | [Author and reviewer workflow](#review-a-support-reply) · [Team storage](docs/workspace-team.md) |
| Agent-to-application events | [AG-UI](https://github.com/ag-ui-protocol/ag-ui) | [Supported event subset](#connect-an-agent-to-your-ui) · [Wire examples](docs/workspace.md#private-interaction-contract) |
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

## Roadmap and releases

[VERSION](VERSION) records the 2.2.0 Core release baseline. For a specific installation, compare its package version with the [changelog](CHANGELOG.md). For a source deployment, also record the Git revision.

| Scope | Where to check status |
| --- | --- |
| Packaged Core | [Release history](CHANGELOG.md) and [package metadata](pyproject.toml) |
| Development features and previews | [Unreleased changes](CHANGELOG.md#unreleased) and the [component catalog](#features-and-capabilities) |
| Pilot and production decisions | [Enterprise qualification](#enterprise-qualification), [open gates by phase](docs/enterprise-30-45.md) and the [roadmap](docs/roadmap.md) |

The roadmap records planned work. Use the linked verification reports to determine what has actually run in a given environment.

### Changes in this checkout

- **Workspace** now supports [reviewed conversations](docs/workspace.md), [shared team history](docs/workspace-team.md), [specialist handoffs](docs/workspace-enterprise.md) and [streamed durable runs](docs/workspace-runtime.md). Use the [operations guide](docs/workspace-operations.md) to investigate blocked work.
- **Time Travel** adds [checkpoint replay and offline branching](docs/time-travel.md). The [qualification record](docs/qa/time-travel.md) covers worker loss, retries, corruption and tenant isolation.
- **Workflows** gained [Core and Web migration checks](docs/workflow-interop.md) and a [worker recovery comparison](docs/workflow-benchmarks.md).
- **Observe and Connect** gained [signed evaluation comparisons and budget checks](docs/observe-ai-controls.md) and [offline connector verification](docs/connect-qualification.md).
- **Studio** added [incident investigation, historical trends and extension review](docs/studio-29.md). The [supervised pilot](docs/studio-pilot.md) covers rejected, withdrawn and approved drafts and a lost response.
- **Release checks** now compare fixture evidence across fresh processes. See [Phase 45 results](docs/qa/enterprise-qualification.md) and the [full changelog](CHANGELOG.md).

## Community and support

Browse the [source repository](https://github.com/maheshvaikri-code/maple-oss) or [report an issue](https://github.com/maheshvaikri-code/maple-oss/issues). Include the version or commit, a minimal example and the outcome you expected. Remove session keys, credentials and customer data before sharing logs.

### Explore the repository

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

### Contributing

For a development environment with the optional model and adapter dependencies, install the extras below. Use synthetic inputs and isolated services for integration tests. See [test prerequisites](docs/runtime-guide.md#testing-and-quality).

```bash
python -m pip install -e ".[dev,llm,security,adapters]"
python -m pytest tests/ -q
```

Keep behavior changes covered by tests, preserve local versus hosted
boundaries, and update the relevant docs, changelog, and review/QA artifact.

### License and attribution

This checkout uses the [Apache License 2.0](LICENSE). Earlier distributions retain their original terms. You can use it in open source projects, proprietary products and hosted services.
[Enterprise support](COMMERCIAL_LICENSE.md) is optional.

Created by [Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)](ATTRIBUTION.md).
