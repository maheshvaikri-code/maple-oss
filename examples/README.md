# MAPLE examples

Choose an example by what you need to verify. For a first message with no services or credentials, use the [in-memory Quick Start](../README.md#quick-start).

| Goal | Example | What you need beyond Core |
| --- | --- | --- |
| Confirm a reply from another process | [Distributed agents](distributed_agents.py) | The `nats` extra and a trusted Core NATS server |
| Recover a ticket after a worker exits | [Durable ticket](durable_ticket.py) | Python 3.11+, the `durable` extra, private PostgreSQL and a local SQLite file |
| Explore tools or delegation | [Model examples](#other-examples) | The `llm` extra and a configured provider |

## Workflow

Use Python 3.12 in a virtual environment with the [checkout](../README.md#installation) installed. From the repository root, inspect both command interfaces offline.

```sh
python -m examples.distributed_agents --help
python -m examples.durable_ticket --help
```

Look for `{worker,requester}` and `{submit,status,work}`. These commands stop before connecting to a broker or database.

### Exchange one message

Install the Python client with `python -m pip install -e ".[nats]"`. The server executable is separate. Use three terminals in the repository root. Activate the same virtual environment in both Python terminals.

| Terminal | Command | Wait for |
| --- | --- | --- |
| 1 · Broker | `nats-server -a 127.0.0.1 -p 4222` | Server listening on loopback |
| 2 · Worker | `MAPLE_NATS_URL=nats://127.0.0.1:4222 python -m examples.distributed_agents worker` | `echo-worker ready. Press Enter to stop.` |
| 3 · Requester | `MAPLE_NATS_URL=nats://127.0.0.1:4222 python -m examples.distributed_agents requester` | `echo-worker replied: Hello, MAPLE!` |

These POSIX shell commands set the address explicitly so an existing environment variable cannot redirect the example. When finished, press Enter in terminal 2 and stop the broker with Ctrl+C in terminal 1.

If the request times out, check the worker prompt, broker address and worker ID. On a shared private broker, choose a unique `--worker-id` and pass it to both roles. This script expects trusted peers and a `nats://` URL. See [secure NATS](../docs/secure-nats.md) for mutual TLS.

## Architecture

The echo and ticket examples run independently. Echo keeps both agents online for one exchange. In the ticket lab, PostgreSQL holds the workflow history and SQLite represents a separate service that can remember an update.

```mermaid
flowchart LR
    R[Requester] <--> N[Core NATS]
    N <--> W[Echo worker]
    C[Ticket client] --> P[PostgreSQL]
    A[Independent approver] --> P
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
    alt Reply arrives within eight seconds
        W-->>N: ECHO_REPLY with original payload
        N-->>R: Route reply
        R->>R: Check sender, receiver, correlation, type and payload
    else Deadline expires
        R->>R: Report request failure
    end
```

A timeout leaves delivery uncertain. Core NATS does not replay lost requests. For work that changes external state, check whether the operation took effect before retrying.

### Recover a ticket

Follow the [private lab setup](../docs/durable-runtime.md#try-it-locally) before running the [ticket exercise](durable_ticket.py). It writes to both databases and can deliberately terminate the worker.

1. Have the schema owner define the `ticket` plan at version 1. Submit the synthetic login issue and keep its run ID.
2. Run a worker once to classify the ticket. Inspect the run with `status` and have an independent approver approve that revision.
3. In the crash exercise, `work tickets.sqlite --crash` exits with code 86 after SQLite commits the update. Wait for the one-second lease to expire.
4. Run the worker again with the **same SQLite file**. The service recognizes the effect key and returns the existing update ID. Check the run history with `status`.

The separate `--opaque` exercise uses a different plan and requires reconciliation because the service cannot deduplicate that update.

## Other examples

- [Autonomous agent](hello_autonomous_agent.py) exposes provider, model, endpoint and goal options through `python -m examples.hello_autonomous_agent --help`. The calculator evaluates expressions. Use trusted inputs only.
- [Multi-agent team](multi_agent_team.py) connects a supervisor, researcher and coder. Search results are simulated, but provider calls can incur charges.
- [Core hello world](helloworld.py) registers a greeting handler and sends to a different agent that the script never starts. Use the echo example to verify receipt.

Before running model examples, check the provider and endpoint, use synthetic prompts and keep credentials in the host environment (`OPENAI_API_KEY` or `ANTHROPIC_API_KEY`).

## Changelog

The [Unreleased notes](../CHANGELOG.md#unreleased) cover correlated requests over NATS and the optional durable runtime. Use this checkout for both previews. The [runtime guide](../docs/runtime-guide.md#durable-workflows) explains when to keep a durable receipt or run a full workflow.
