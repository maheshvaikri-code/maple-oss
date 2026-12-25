# MAPLE examples

Start with [distributed agents](distributed_agents.py) for a round trip
between two Python processes. This example needs a trusted Core NATS broker
and no model credentials. The [ticket lab](durable_ticket.py) exercises
recovery with a separate PostgreSQL runtime.

## Workflow

From the repository root, install the checkout in a virtual environment.
Inspect the command options without connecting to a broker.

```bash
python -m pip install -e ".[nats]"
python -m examples.distributed_agents --help
```

1. Start a local NATS server on loopback. The Python extra provides the
   client only. With the server executable installed, run
   `nats-server -a 127.0.0.1 -p 4222`.
2. In a second terminal, run `python -m examples.distributed_agents worker`.
   Wait for the ready prompt.
3. In a third terminal, run `python -m examples.distributed_agents requester`.
   Look for `echo-worker replied: Hello, MAPLE!`.
4. Press Enter in the worker terminal. Stop your local broker with Ctrl+C.

Use the same virtual environment and repository root for both processes.
For a different private broker, set the same `MAPLE_NATS_URL` in both
terminals. It defaults to `nats://127.0.0.1:4222`. On a shared broker pass
the same unique `--worker-id` to both commands. This example assumes trusted
peers. The [mutual TLS channel](../docs/secure-nats.md) is separate.

## Architecture

The echo and ticket examples run independently. PostgreSQL holds workflow
state. SQLite stands in for an external ticket service.

```mermaid
flowchart LR
    R[Requester] <--> N[Core NATS]
    N <--> W[Echo worker]
    C[Ticket client] --> P[PostgreSQL]
    A[Approver CLI] --> P
    T[Ticket worker] <--> P
    T --> S[SQLite ticket service]
```

## Sequence

```mermaid
sequenceDiagram
    participant R as Requester
    participant N as Core NATS
    participant W as Echo worker
    R->>N: ECHO with correlation ID
    N->>W: Deliver request
    W-->>N: ECHO_REPLY with original payload
    N-->>R: Route reply
    R->>R: Check sender, receiver, correlation, type and payload
```

The requester waits up to eight seconds. A timeout leaves delivery uncertain.
Core NATS does not replay lost requests.

## Other examples

| Example | Requirements and scope |
| --- | --- |
| [Durable ticket](durable_ticket.py) | Use Python 3.11+, the `durable` extra and a [private PostgreSQL lab](../docs/durable-runtime.md). Follow the file's plan definition, submit, work, status and independent approval steps. The optional crash exits with code 86 after SQLite commits. Wait for lease expiry and reuse the same ledger for keyed recovery. Opaque effects require reconciliation. |
| [Hello autonomous agent](hello_autonomous_agent.py) | The `llm` extra supports OpenAI and Anthropic. Inspect `python -m examples.hello_autonomous_agent --help` before choosing a model and endpoint. The calculator evaluates expressions, so keep inputs trusted. |
| [Multi-agent team](multi_agent_team.py) | A supervisor shares context with a researcher and coder. Search results are simulated. Model calls can still contact OpenAI and incur charges. |
| [Core hello world](helloworld.py) | Historical one-way example. It registers a greeting handler but targets a different agent that the script never starts. Use the echo workflow to verify receipt. |

Keep provider keys in the host environment (`OPENAI_API_KEY` or
`ANTHROPIC_API_KEY`). Use synthetic prompts and check the configured model
before running provider-backed examples.

## Changelog

[Unreleased](../CHANGELOG.md#unreleased) describes distributed NATS requests
and the optional durable runtime. Run these previews from this checkout.
See [getting started](../docs/getting-started.md) for Core basics and the
[root README](../README.md) for release status.
