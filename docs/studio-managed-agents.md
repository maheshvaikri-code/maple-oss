# Managing agents in Studio

**Build → Agents** brings together three distinct records. Managed agents have independent definitions, test results and deployments. The [shared draft](studio-build-agents.md) is a single practice agent used across other Studio tools. Registered agents are observations from the runtime. An offline deployment never modifies a registration.

[Definition editor](qa/studio-managed-create.png) · [Reviewer session](qa/studio-managed-review.png) · [Running release](qa/studio-managed-release.png)

Use the [agent builder](studio-agent-builder.md) for versioned instructions, reference text, response limits, custom refusal terms and repeatable tests. The rehearsal below uses an agent without saved cases.

## Run a release rehearsal

Start the [private unified lab](studio-ecosystem.md#start-a-private-exercise). Use the author URL and matching key in one private browser profile and the reviewer URL and key in another. Only put synthetic data in the lab. Closing the lab clears the catalog, memory, decisions, metrics and deployments. This setup separates credentials and actions for rehearsal. Both keys are available to the lab operator, so it cannot establish that two different people took part.

1. As author, select **New agent**. Name it `Access-Desk`. Keep researcher, concise, lookup, summarize, access, session and citations. Set the prompt to `Review {topic}`. Create the agent.
2. Test `access`. Inspect the citation and execution trace. Then try a topic without an entry in the guide. The failed check blocks staging. Test `access` again.
3. Stage the tested version with two replicas. Run a staging request twice. Instance numbers show which replica handled each request. Release uses a separate set of instances.
4. Choose the release replica count and request release. In the reviewer profile select **Refresh agents**, choose the agent and inspect its definition, evidence and requested count. Reject or approve. Rejection leaves the existing release untouched.
5. Back in the author profile select **Refresh agents**, check the decision and promote the approved version. Approval alone does not deploy it. Run the release, stop it, start it again and verify the generation and work counters.
6. Edit the definition. A new version starts with no qualifying test. The existing release still runs its pinned version. Use **Version history** to compare earlier settings and restore one as a new version. Repeat the release process and try **Roll back**. Inspect the target before confirming. A slot without a previous version becomes empty.
7. Clone a definition under a new name to experiment independently. Stop both environments and resolve open reviews before archiving. Unarchive to use the agent again.

## What the controls do

| Setting | Runtime behavior |
| --- | --- |
| Pattern and model | MAPLE researcher, planner or critic runs through a fixed simulated provider with concise or detailed output. There is no live LLM connection. |
| Tool | Lookup queries a synthetic guide. Inventory uses an in-process MCP sample. None disables tools. No network access or arbitrary tool loading. |
| Skill and knowledge | Summarize or checklist changes the output. Select the access guide, returns guide or no guide. |
| Memory | Session retains up to four successful topics per isolated context. Off omits prior topics. Deployments and tests have separate memory. Generation changes clear replica context. |
| Guardrail | Citations requires evidence from a tool. Standard permits uncited output. Both apply a deterministic synthetic input check. This is a lab fixture, not a production safety classifier. |
| Prompt | Exactly one `{topic}` placeholder. Maximum 256 UTF-8 bytes for the prompt and 128 for the topic. |
| Capacity | One to four in-process replicas per environment. Requests rotate among per-replica contexts. Stop prevents invocation. Restart creates a new generation. Release scaling is capped by the approved replica count. There are no host processes or infrastructure provisioning behind these controls. |
| Usage | Per-agent runs, failures, pass rate and mean latency include tests and invocations across all versions. Registered workers have separate task outcomes from up to 50 recent runs. Their completion percentage uses only completed and failed tasks. Tokens are synthetic. Estimated cost is one USD micro per synthetic token. Elapsed time is measured locally, with no billable usage. |

## How the page is wired

```mermaid
sequenceDiagram
  participant A as Author
  participant S as Studio API
  participant F as Agent catalog
  participant R as Reviewer
  A->>S: Create definition and test revision
  S->>F: Check scope, budget and input
  F-->>A: Evidence, usage and new revision
  A->>S: Stage version and request release
  R->>S: Read definition and evidence
  R->>S: Decide at current revision
  A->>S: Refresh and promote
  S->>F: Check exact approval and consume it
  F-->>A: Pinned release and capacity
```

The browser uses authenticated `POST /api/agent-fleet` on the session origin. An empty object reads the current catalog. A command includes `op`, the catalog `revision`, the server-generated agent `id` (empty for creation) and exact `fields`. Use the latest catalog revision even when another agent changed. Agent version, catalog revision and deployment generation are separate counters. The server derives role, tenant and workspace. The reviewer sees definitions and redacted evidence. Raw execution output, traces and private replica memory stay out of the reviewer response.

| Command | Fields |
| --- | --- |
| create, save | name, pattern, model, tool, skill, knowledge, memory, guardrail, prompt and optional [builder](studio-agent-builder.md#lab-api) |
| preview, suite | config for preview with an empty ID, empty fields for the selected agent’s saved suite |
| clone, restore | name for clone, version for restore |
| archive, unarchive, promote, cancel | Empty object |
| test | topic |
| stage, submit | replicas |
| decide | approve, a boolean |
| operate | environment, action and, only for scale, replicas |
| invoke | environment and topic |

The lab supports 16 agents with 32 versions each. Archiving preserves history and does not reclaim an agent slot. A successful test attempt, stage, promotion or invocation consumes one shared work unit, including completed guardrail refusals. Settings → Quotas controls the work budget. Settings → Feature Controls governs staging. Stop and rollback remain available when staging is disabled.

A 400 indicates invalid fields, 403 denied authority and 409 conflicting state or limits. Refresh and inspect the deployment and recent activity after a conflict or uncertain response before deciding whether another command is appropriate. Activity is a bounded sample of recent successful commands, not a permanent audit archive.

[Design and scope](adr/273-studio-managed-agents.md) · [Verification](qa/studio-managed-agents.md)
