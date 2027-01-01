# MAPLE Agents

[Python example](#run-a-local-agent) · [Studio](#use-studio) · [Context](#manage-context) · [Patterns](#compose-text-stages) · [Qualification](qa/agents-126.md)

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

## Run a local agent

Use Python 3.10 or later in the checkout with MAPLE installed. The optional `maple.agents` namespace leaves `maple.agent` intact. This example runs offline. The simulated provider requests a real call to the trusted function, then receives its result.

```python
from maple.agents import Knowledge, Memory, PromptBook, agent, simulated, tool
from maple.llm import ToolCall

@tool
def stock(sku: str) -> int:
    """Look up a synthetic stock count."""
    return {"demo": 42}[sku]

def reply(message):
    if message == "Check stock":
        return ToolCall("one", "stock", {"sku": "demo"})
    return "Available " + message

worker = agent("inventory", model=simulated(reply), tools=[stock], max_steps=2)
response = worker.run("Check stock")
assert response.output == "Available 42"
assert response.steps == 2
print(response.output)
```

Simulation passes the latest message text to the callback. It counts words in that message and the synthetic answer, counting a tool request as one output unit. Use these values to check control flow only. No provider account, API key or browser session is required for the Python example.

## Use Studio

Run `PYTHONPATH="$PWD" python apps/maple-web/agent_lab.py` from the repository root in a private terminal. Open the printed loopback address and use a one-time runner code. In **Agent playground**, select a synthetic goal and choose Researcher, Planner or Critic. Select **Run preview**. Select a planned stage to inspect its purpose. After execution, compare the completed stages with the source citation, synthetic usage, model steps and trace. Switching selection clears the previous result. The preview never opens the team journal. The queue below it retains its own [review process](agent-harness.md#run-studio).

The Studio endpoint accepts only these fixed choices from a runner. Arbitrary prompts, documents, models and handlers stay outside this endpoint. Sign out and press Return in the terminal to close the disposable lab.

![Local Studio preview with the plan stage selected](qa/agents-126-studio.png)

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

## Choose model and tools

A `Gateway` maps an exact alias to a zero-argument factory that returns an existing `LLMProvider`. Choose the factory in trusted application configuration. This lets the host supply the same interface for a local provider or a hosted adapter without accepting endpoint URLs, account names or keys from a user. An unknown alias fails closed. Passing a provider directly reuses that object across calls.

Decorate synchronous functions using `@tool`. Give each parameter an explicit scalar annotation (`str`, `bool`, `float` or `int`) and a descriptive docstring. The decorator builds a strict input model and a native Tool. Only explicitly supplied tools are registered. The host remains responsible for output size and side effects.

Use `middleware=[check]` for a callback with two arguments. It receives `("before", goal)` on entry and `("after", response)` on return. Return exactly `True` to permit the next step. Exit checks run in reverse registration order. A denied exit withholds the response. Set `output_model` to a Pydantic model to validate a structured response before exit checks.

Use `max_steps` (1–32) and `max_tokens` (1–1,000,000) to limit a goal. Invalid typed output fails immediately by default. Allow up to three corrections via `max_output_retries` with an output model and sufficient steps and tokens. A refused, invalid or failed run raises ValueError. Never automatically retry a tool with uncertain effects.

For shared admission, pass `quota=Quota(private_path, {"tenant": 4096}, window_seconds=60)` and an authenticated `tenant` to agents using the same local quota database. Import Quota from maple.agents. The full configured token ceiling is charged at admission, including failed attempts. Rejects by input middleware occur before admission. This is a local admission limit. Provider-reported usage is a separate per-run check.

## Manage context

Keep a PromptBook per trusted workspace. Each save creates an immutable revision and activates it. Templates accept plain named fields. Supply exactly the names in the template and use doubled braces for literal braces. This history is in memory.

```python
book = PromptBook()
first = book.save("lookup", "Find the {topic} policy.")
book.save("lookup", "Check {topic} against the handbook.")
book.rollback("lookup", first)
assert book.render("lookup", topic="billing") == "Find the billing policy."

kb = Knowledge()
kb.add("handbook", "Billing disputes need a reference.", metadata={"region": "US"})
hit, = kb.search("billing", metadata={"region": "US"})
assert hit.citation == "handbook#1"
```

Use inline text or pass `format="csv"` or `format="json"`. Sources must be unique. Each document is limited to 64 KiB and an index holds up to 100 chunks. For larger systems use the [retrieval lifecycle](retrieval-lifecycle.md). With an embedding provider, Knowledge combines lexical and positive vector matches by reciprocal rank fusion. Metadata constraints filter both lists before fusion. An optional native reranker scores candidates before the result limit. Citations address chunks of the indexed representation.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as directory:
    path = Path(directory) / "memory.sqlite"
    memory = Memory(path, tenant="demo", session="case-7")
    memory.remember("Billing review requested.")
    reopened = Memory(path, tenant="demo", session="case-7")
    assert reopened.recall("billing") == ("Billing review requested.",)
```

Use one writer. Memory retains the latest 64 events per tenant and session, each up to 1,024 bytes. Pass a trusted embedding provider for semantic recall. Recall reindexes that scope on demand. The application explicitly chooses which memories to retain and send to a model.

## Compose text stages

Each stage takes a string and returns a string or a native Result containing text. A failed Result stops downstream work. Trusted callables should sanitize their exceptions. Nested compositions allow 32 declared calls, eight workers and eight levels. These limits apply to the declared composition. They cannot bound work performed inside arbitrary host code. Parallel peers finish before the caller receives a result or error.

| Builder | Execution |
| --- | --- |
| `serial(a, b)` | Pass the first result into the next stage |
| `parallel(a, b)` | Run peers concurrently and join text in declaration order with newlines |
| `conditional(test, yes, no)` | Use an explicit boolean to select one path |
| `supervisor(route, workers)` | Route to one registered name |
| `researcher(search, synthesize)` | Collect evidence and produce a synthesis |
| `planner(plan, execute)` | Pass a plan to a trusted executor |
| `critic(draft, review, revise)` | Revise once with the draft and review |
| `swarm(a, b, decide=judge)` | Submit ordered proposals to one decision stage |
