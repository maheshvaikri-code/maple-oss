# MAPLE demonstrations

Use this directory to study how earlier projects connected AutoGen and CrewAI
to MAPLE. For a runnable example of the adapter boundary, start with the
[offline CrewAI tests](../tests/adapters/test_crewai_adapter.py). They exercise
message creation and resource allocation without a model, API key or live crew.

## Workflow

1. From the repository root, install the checkout with the `dev` extra in a
   virtual environment.
2. Run the three checks below. The first checks tool names and a returned
   message ID. The others check a two-unit allocation and priority mapping.
3. Compare the [adapter](../maple/adapters/crewai_adapter.py) with the
   [historical scripts](#contents) before adding a real framework or model host.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q tests/adapters/test_crewai_adapter.py
```

## Architecture

```mermaid
flowchart LR
    T[Offline tests] --> A[CrewAIAdapter]
    A -->|send| D[DummyAgent]
    A -->|request resources| R[ResourceManager]
    D -->|owns| R
    A -->|translate priority| P[MAPLE Priority]
```

## Sequence

The test agent returns an ID without delivering to a peer. A passing test
therefore says nothing about network latency or an external task completing.

```mermaid
sequenceDiagram
    participant T as Offline test
    participant A as CrewAIAdapter
    participant D as DummyAgent
    T->>A: Communicate hello at HIGH priority
    A->>A: Build CREWAI_FUNCTION_CALL message
    A->>D: send(message)
    D-->>A: Result.ok with message ID
    A-->>T: Success and message ID
```

## Contents

| Historical source | What to check before reuse |
| --- | --- |
| [Comparison fragment](adapters_demo/performance_comparison_demo.py) | Relies on a top-level adapter import and undefined agents, tasks and adapter instance. Its speedup comment is an expectation without benchmark evidence. |
| [AutoGen coding team](autogen/multi_agent_codeing_team.py) | Imports AutoGen separately and simulates the completion check. Review model and code execution settings before running any tasks. |
| [CrewAI research team](gpt_oss/maple_crewai_agent_research_team.py) | Assumes CrewAI, its tools and a configured model endpoint. Review search tools for outbound requests. |
| [Setup helper](gpt_oss/auto_setup_script.py) | Probes local services and can install software. Read it before use. The offline tests need none of these actions. |

## Changelog

The [2.0.0 release notes](../CHANGELOG.md#200---2026-08-29) describe the
HTTP A2A dependency. In this [checkout](../pyproject.toml), the `adapters`
extra installs `requests` alone. Installations of AutoGen or CrewAI remain
separate decisions. For Core examples see [examples](../examples/README.md)
and the [API reference](../docs/api-reference.md).
