# MAPLE Agents

Build a bounded agent on top of MAPLE Autonomy. Start with an explicit model and a small set of trusted functions. Use a pipeline when you know the order of work and an agent when a model should decide whether it needs a tool.

```mermaid
flowchart LR
    A[Trusted application] --> B[Prompt and evidence]
    B --> C[Agent]
    C --> D[AutonomousAgent]
    D --> E[Model provider]
    E --> F{Tool requested?}
    F -->|Yes| G[Validate and dispatch a registered tool]
    G --> D
    F -->|No| H[Validate the response]
    H --> I[Output and usage]
    D -->|Policy or budget denied| J[Stop]
```

## Pick the execution path

| Need | Entry point |
| --- | --- |
| One model with a few tools | Configure one agent and call its run method |
| Cited answers | Ingest approved material, filter sources and pass the selected passages as evidence |
| Fixed sequence, fan-out or routing | Compose trusted text stages. Wrap an agent call as a stage that returns text |
| Durable work, retries and recovery | Use [MAPLE Durable](../README.md) and the existing host policies |
| Supervised synthetic team with independent release | Use the [Agent Harness](agent-harness.md) |
| Test cases, fault injection and recovery drills | Use the [Test Harness](harness.md) |

## Trust and failure boundaries

Treat Python handlers, model factories, middleware, embedding providers and rerankers as host code. A function signature describes acceptable arguments. It cannot isolate a handler, grant permission or make external writes safe. Set deadlines at the provider and handler boundary. A failed run is not evidence that an earlier tool had no effect. Check the execution journal before retrying work that could change anything.

Keep secrets out of templates, documents, results and traces. Derive tenant and session identifiers from authenticated host state. Keep local stores under a private directory. Memory contains application text. Host access controls, retention and backup procedures still apply. Apply source permissions before indexing and before passing evidence to a model. Treat retrieved text as untrusted content.

For a process restart, recreate trusted registrations from reviewed code. Reopen only the intended memory scope. Use a fresh model factory for independent runs with stateful providers. Restoring a previous prompt changes future renders. It cannot undo a prior action.
