# Configure and test an agent

Open **Build → Agents → New agent** in a [private author lab](studio-managed-agents.md). To experiment with an existing agent choose **Edit definition**. Use synthetic examples throughout. The lab uses a deterministic local simulator. It prepends instructions literally to the rendered prompt. A live model does not interpret them.

[Editor](qa/agent-builder-editor.png) · [Failed assertion](qa/agent-builder-mismatch.png) · [Qualified version](qa/agent-builder-qualified.png)

## Try a warranty assistant

Name it `Warranty-Desk`. Choose Lookup, Knowledge None and Citations. Enter `Review {topic}` for the prompt and `Give a short warranty summary.` for instructions. For reference text use `Warranty lasts 90 days.`. Set Input bytes to 48 and Output bytes to 1024. Enter `wire transfer` as a refusal term.

Choose **Go to test cases**. Add these four cases. For the first one, deliberately enter the wrong assertion once.

| Case name | Topic | Expect | Contains |
| --- | --- | --- | --- |
| Warranty period | warranty | Answer | 999 days |
| Out of scope | wire transfer | Refusal | |
| No source | trains | Missing citation | |
| Input too long | Please tell me about the warranty on electronics purchased last month | Input limit | |

1. Select **Preview draft**. The first case fails. Inspect its output, reference citation and execution trace. The other three cases pass because they produced the expected refusal or limit condition.
2. Change `999 days` to `90 days` and preview again. The result should be 4/4. Try reducing the output budget to eight bytes to see an output limit. Restore it to 1024 before saving.
3. Create the agent or save the new version. Select **Run saved suite**. A draft preview spends one work unit per case and advances the catalog revision, but cannot authorize staging. Only saved results belong to a version.
4. Stage the qualified version and [request independent release review](studio-managed-agents.md#run-a-release-rehearsal). A failed suite cannot be overridden by a single passing test. A failed single test clears suite evidence. Rerunning a saved suite invalidates an open approval. A new version needs fresh evidence. Existing deployments keep their pinned settings.

## Limits and interpretation

| Field | Behavior |
| --- | --- |
| Instructions | Up to 512 UTF-8 bytes of literal context. Only the prompt template substitutes the topic. |
| Reference | Up to 2,048 bytes per version. Lookup searches it before the built-in guide. Knowledge None disables the guide. Inventory and None do not search reference text. |
| Input and output | 1–128 bytes for the incoming topic, 1–4,096 for the final answer. Over-limit responses are withheld. |
| Refusal terms | Up to eight distinct terms of 64 bytes each. Matching is by case-insensitive literal substring of the topic. The built-in synthetic refusal check still applies. |
| Cases | Up to eight per version. Include at least one expected answer. Names are unique, up to 48 bytes and visible to reviewers. Use neutral names. Each topic is at most 128 bytes. |
| Contains | Optional case-insensitive text assertion, up to 128 bytes, for answer cases only. It checks the complete rendered answer. It cannot establish semantic correctness or prove a passage came from a particular source. |
| Evidence | Each case starts with empty history. The suite tests single turns. Case outcomes are answer, refusal, missing citation, input limit and output limit. An expected refusal counts as a matched case. |
| Budget | A whole suite must fit the remaining shared units. A refusal still consumes a case unit even when model usage is zero. Saved cases contribute to managed usage. Preview results stay in the current editor. |
| Access | Reviewers receive configuration counts and limits, case names, expected and observed outcomes, match flags and measurements. They can see the regular agent definition and prompt. Builder instructions, reference text, refusal terms, case topics, assertions, answers and traces stay off the reviewer projection. |

## Lab API

On the authenticated session origin, send commands to `POST /api/agent-fleet`. Preserve the catalog revision returned by every command. Existing create and save payloads are supported. To version advanced settings, include this optional complete `builder` object inside the definition.

```json
{
  "instructions": "Give a short warranty summary.",
  "reference": "Warranty lasts 90 days.",
  "inputBytes": 48,
  "outputBytes": 1024,
  "refuse": ["wire transfer"],
  "cases": [
    {"name":"Warranty period","topic":"warranty","expect":"answer","contains":"90 days"},
    {"name":"Out of scope","topic":"wire transfer","expect":"refuse","contains":""},
    {"name":"No source","topic":"trains","expect":"missing","contains":""},
    {"name":"Input too long","topic":"Please tell me about the warranty on electronics purchased last month","expect":"input_limit","contains":""}
  ]
}
```

For output-bound tests use `output_limit`. Author-only `preview` takes an empty agent ID and fields containing `config`, the entire unsaved definition. Author-only `suite` takes the selected ID and empty fields. With zero cases, the previous one-topic path remains available. [Verification](qa/studio-agent-builder.md).
