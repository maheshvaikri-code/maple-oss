# MAPLE demonstrations

Use the [CrewAI adapter tests](../tests/adapters/test_crewai_adapter.py) to trace a tool call from a framework into MAPLE. The scripts in this directory are historical examples. For a working exchange between agents, start with the [offline Quick Start](../README.md#quick-start) or the [two-process example](../examples/README.md).

## Workflow

From the repository root, use a Python 3.12 virtual environment with the [checkout](../README.md#installation) and its `dev` extra installed (`python -m pip install -e ".[dev]"`). The tests run without CrewAI, a broker, model credentials or a running crew.

```sh
python -m pytest -q tests/adapters/test_crewai_adapter.py
```

Expect **3 passed**. Match each test to the behavior you want to adapt.

| Check | Input | Expected result |
| --- | --- | --- |
| Tool registration and communication | Send `hello` to `agent-peer` at `HIGH` priority | The adapter exposes communication, resource and secure-link tools. The send returns a success status and a message ID. |
| Allocation | Register four compute units and request two | The injected manager allocates two units. |
| Task priority | Map `HIGH` and `unknown` separately | The first stays high. The unknown value falls back to medium. |

The first test checks the secure-link **name** only. It never negotiates a link. The last test covers task priority mapping, so its fallback does not imply that a send accepts arbitrary priorities.

## Architecture

The [adapter](../maple/adapters/crewai_adapter.py) uses the agent supplied by its caller. The tests substitute a local agent for transport while exercising a real [resource manager](../maple/resources/).

```mermaid
flowchart LR
    T[Offline tests] --> A[CrewAIAdapter]
    A -->|send| D[DummyAgent]
    D -->|owns| R[ResourceManager]
    A -->|allocate| R
    A -->|map task priority| P[MAPLE Priority]
```

## Sequence

```mermaid
sequenceDiagram
    participant T as Offline test
    participant A as CrewAIAdapter
    participant D as DummyAgent
    T->>A: Communicate hello to agent-peer
    A->>A: Build CREWAI_FUNCTION_CALL at HIGH priority
    A->>D: send(message)
    D-->>A: Result.ok with message ID
    A-->>T: Success and message ID
```

The ID comes from the message itself. No peer receives it. In a live integration, check the returned status before reading the ID or allocation. For example, an agent without a resource manager returns `RESOURCE_MANAGEMENT_UNAVAILABLE`.

## Contents

Review dependencies and side effects before borrowing code from these scripts.

| Historical source | What to check before reuse |
| --- | --- |
| [Comparison fragment](adapters_demo/performance_comparison_demo.py) | The top-level import assumes a different module layout. The agents, tasks and adapter instance are undefined. The speedup comment has no supporting measurements. |
| [AutoGen coding team](autogen/multi_agent_codeing_team.py) | Requires AutoGen and simulates the completion check. Review model access and code execution settings. |
| [CrewAI research team](gpt_oss/maple_crewai_agent_research_team.py) | Assumes CrewAI, its tools and a configured model endpoint. Search tools can send outbound requests. |
| [Setup helper](gpt_oss/auto_setup_script.py) | Probes services and can install software. The offline workflow needs no setup helper. |

## Changelog

[Core 2.0.0](../CHANGELOG.md#200---2026-08-29) added the CrewAI tool implementations and structured failures for missing services. The [`adapters` extra](../pyproject.toml) installs only `requests`. Hosts supply their own AutoGen or CrewAI runtime. See the [integration guide](../docs/runtime-guide.md#integrations-and-protocol-boundaries) for other adapters.
