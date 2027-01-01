# Explore the MAPLE ecosystem

Choose **Ecosystem** in a Studio workspace. Search by name, identifier or description, or narrow the list to a group. Select an entry to see the destination and the individual command or source module. A source path points to the implementation. It does not imply a separately runnable service.

[Light theme](qa/unification-light.png) · [Dark theme](qa/unification-dark.png) · [Verification](qa/unification.md)

The 50 entries group functional areas. The [98 detailed inventory items](studio-capabilities.md) break them down by responsibility. The original **Capabilities** page keeps 30 common tasks. These counts overlap.

| Session without a control server | Offline panels | Studio destinations only | Standalone only | Setup or additional role required |
| --- | ---: | ---: | ---: | ---: |
| Normal author | 0 | 22 | 26 | 2 |
| Unified lab author | 37 | 13 | 0 | 0 |
| Unified lab reviewer | 1 read-only | 16 | 26 | 7 |
| Normal reviewer or managed reader | 0 | 17 | 26 | 7 |

Discovery uses a fixed registry and the effective role. It does not probe installations. Several components share one exercise. Existing dashboards can require their own data sources. Separate administration, reporting and debugger processes keep their own sign-in boundaries.

## Start a private exercise

Use an unprivileged POSIX account with Python 3.12, the [Studio prerequisites](management-studio.md#try-the-disposable-lab) and PostgreSQL 17 tools. From a trusted checkout with the environment active, include the local Web and Bot modules.

```sh
PYTHONPATH="$PWD/apps/maple-web:$PWD/apps/maple-bot/src:$PWD" python -m tests.studio_lab --unified
```

Keep the terminal open and private. Use the author URL and matching key in one private profile. Use the reviewer URL and matching key in a separate profile. Keep the additional workflow approval key with the reviewer. Never paste it into the ecosystem form. Use synthetic content only. With the default command, press Enter in the launcher to discard the lab, including history and staged configuration. To keep synthetic Designer work across sessions, follow [Graph Designer projects](graph-advanced.md). There is no migration or background service to undo.

For graph delivery, use the separate `graphApprovalKey` in the reviewer session. Follow [Design, approve and run an invoice](studio-graph-delivery.md).

1. Open **Agents SDK**. Name the agent, keep lookup enabled, select a simulated model and save. Each change applies to the same agent across the intelligence panels.
2. Under **Lab action**, run the agent with topic `access`. Inspect the response, evidence IDs, trace and synthetic token counts. Evaluate the last run immediately. The evaluation checks cited evidence and lookup use. Observe receives metrics without the prompt or reply.
3. Stage a passing evaluation. This copies the configuration and active prompt into an offline slot and checks a fresh fixture. Documents and session memory stay behind. Test the slot or revert it. Staging grants no workflow approval.
4. Open **Graph Designer → Routes** for conditional routing. Use [Build → Workflows](studio-workflows.md) to save project versions, test handlers, request deployment, replay synthetic runs or submit a separate ordered path. Policy proposals use **Review inbox**. [Workflow review](studio-pilot.md) and policy review use different credentials.
5. In **Time Travel**, replay, branch and compare the built-in run. Under **Monitoring and Operations**, back up that history, verify a restored copy and inspect readiness. This checks the original and latest branch only. It does not restore the active database or back up the entire Studio workspace.

```mermaid
sequenceDiagram
    actor Author
    participant Studio as Studio or CLI
    participant Lab as Local workspace
    participant Ledger as Observe
    actor Reviewer
    Author->>Studio: Choose a component
    Studio->>Lab: Read scope and revision
    Lab-->>Studio: Role-filtered catalog
    Studio->>Lab: Run with current revision
    Lab->>Ledger: Record synthetic usage
    Lab-->>Studio: Author result and next revision
    Studio->>Lab: Evaluate that result
    Lab->>Ledger: Record score
    Reviewer->>Lab: Read activity with separate session
    Lab-->>Reviewer: Actions and limits without author content
```

## Operate from a terminal

Set `PORT` to the port in the trusted local author URL. Enter the corresponding Studio key at the hidden terminal prompt. The CLI prints JSON, which can contain author inputs. Keep it private. Use revision 0 only in a new lab.

```sh
python -m tools.studio_ecosystem --port "$PORT" --component agents-sdk
python -m tools.studio_ecosystem --port "$PORT"
printf '%s' '{"topic":"access"}' | python -m tools.studio_ecosystem --port "$PORT" --op run --revision 0
```

The client sends JSON via `POST /api/ecosystem` to the exact loopback origin with the session bearer and matching Origin. Discovery uses `{}`. Commands take the form `{"op":"run","revision":0,"fields":{"topic":"access"}}`. The tenant, workspace and role always come from the server. A successful command returns a fresh snapshot and `result.op` with `result.data`. Only the author sees that result. Everyone in the lab sees limits and the last 32 successful operations with role, revision and elapsed milliseconds.

| Operation | Example fields | Effect or evidence |
| --- | --- | --- |
| configure | `{"name":"Desk","pattern":"researcher","model":"concise","tool":"enabled"}` | Choose researcher, planner or critic, concise or detailed, enabled or disabled |
| prompt | `{"template":"Review {topic}"}` | Append a template with exactly one placeholder |
| rollback | `{"revision":1}` | Activate a prompt revision independently of the command revision |
| ingest | `{"source":"policy","format":"text","text":"Access requires review."}` | Add a unique source, text, JSON or CSV, up to 16 sources |
| search | `{"query":"access"}` | Ranked knowledge hits |
| remember | `{"text":"Access requires review."}` | Add a session note |
| recall | `{"query":"access"}` | Matching notes |
| run | `{"topic":"access"}` | Run a simulated model with the selected tool policy |
| evaluate | `{}` | Score the immediately preceding run |
| deploy | `{}` | Stage immediately after a passing evaluation |
| smoke | `{}` | Verify the current slot |
| revert | `{}` | Restore the previous slot or clear the first |
| protocol | `{}` | Discover a peer, exchange a pulse and verify the reply in memory |
| feature | `{"name":"scheduling","enabled":false}` | Toggle scheduling, applications or staging. All start enabled |
| pool | `{"east":1,"west":2}` | Set 1–4 slots per worker. Both start at 2 |
| schedule | `{"interval":15,"jobs":5,"paused":false}` | Set 1–1440 virtual minutes and 1–12 jobs. Defaults to 30 minutes and five jobs, unpaused |
| advance | `{}` | Advance once to the next due minute and inspect placement. No background timer |
| bot | `{"question":"Who reviews access?"}` | Ask the offline Bot. Maximum 512 UTF-8 bytes |
| workspace | `{"question":"Who reviews access?","document":"Security reviews access."}` | Return evidence and source. Question up to 512 bytes and 500 trimmed characters without controls. Document up to 4096 bytes |
| web | `{"budgetCents":12000,"maxDays":5}` | Compare three fixed offers. Use 1–1000000 cents and 1–365 days. Returns a zero-based winner or null |
| network | `{"topic":"access"}` | Choose access, billing or delivery. Simulated release stops for review |
| placement | `{"slots":2,"outage":true}` | Simulate scheduling with 1–4 slots and optional outage |
| team | `{"goal":"Review access"}` | Stop at review for access, billing or delivery |
| connectors | `{}` | Inspect MCP and messaging contracts without sending |
| applications | `{}` | Run Bot and Workspace fixtures, check simulated Web Network review when available |
| replay | `{}` | Read the synthetic checkpoint |
| branch | `{"budget":800}` | Offline alternative with budget 100–10000 excluding 1200 |
| compare | `{}` | Compare the latest branch with the original |
| backup | `{}` | Copy and check synthetic run history |
| restore | `{}` | Verify a separate restored copy |
| readiness | `{}` | Report local prerequisites and recovery evidence |
| settings | `{"limit":32,"paused":false}` | Change this lab's work limit and pause flag |

An author snapshot includes `controls.features`, `controls.pool` and `controls.schedule`. Disabling scheduling blocks pool, schedule, advance and placement. Disabling applications blocks all four individual exercises and the combined applications command. Disabling staging blocks deploy and smoke. You can still revert an existing staged slot, inspect and re-enable features. These switches govern this endpoint only. Configuration changes consume a revision without spending a work unit. Each advance or application exercise costs one unit. See the [scheduling walkthrough](studio-actions.md#try-a-scheduling-change).

Names and source IDs accept up to 64 ASCII letters, digits, dots, underscores or hyphens and must start with a letter or digit. Templates allow 256 UTF-8 bytes, documents 4096, notes 512, queries and topics 128. The entire request must fit 16 KiB. The UI and CLI time out after 15 seconds.

Each successful command advances the shared revision, including searches. A lab accepts 256 commands. Runs, evaluations, staging, smoke checks, team runs, application checks, protocol probes, scheduling and branching also consume one work unit apiece. Pause blocks those operations. The default budget is 32, adjustable from 1 to 128 and never below usage. Other Studio tools retain their own controls.

On 400 check fields and prerequisites. On 403 check the session, role and origin. On 409 refresh and inspect usage, pause and revision. A malformed request may return 422. On 503 or a lost reply, read the current state and audit before deciding whether another command is appropriate. There is no automatic retry. A revision protects against a second successful submission at that revision. It does not provide crash recovery. End the lab to reset a full journal.

## Component directory

The table shows the unified author view. The shortcut column names the existing Studio screen when one is available. Lab panels reuse native components with the restrictions above. Standalone commands can have separate prerequisites and permissions.

### Build

| Component | Lab panel | Studio shortcut | Standalone entry |
| --- | --- | --- | --- |
| Core | protocol | — | `maple/core/__init__.py` |
| Protocol | protocol | — | `maple/core/serialization.py` |
| Agent Runtime | — | Agents | `maple/agent/agent.py` |
| Broker | protocol | — | `maple/broker/broker.py` |
| Discovery | protocol | Agents | `maple/discovery/registry.py` |
| Communication | protocol | — | `maple/communication/__init__.py` |
| Mailbox | — | Workbench → Mailbox | `maple/core/mailbox/__init__.py` |
| Resources | placement | — | `maple/resources/manager.py` |
| Agents SDK | intelligence | — | `maple/agents/__init__.py` |
| Autonomy | intelligence | — | `maple/autonomy/agent.py` |
| Agent Harness | team | — | `maple/agent_harness/__init__.py` |

### Intelligence

| Component | Lab panel | Studio shortcut | Standalone entry |
| --- | --- | --- | --- |
| LLM | intelligence | — | `maple/llm/provider.py` |
| Model Gateway | intelligence | — | `maple/agents/_runtime.py` |
| Prompt Engine | intelligence | — | `maple/agents/_context.py` |
| Tool SDK | intelligence | Workbench → Extensions | `maple/autonomy/tools.py` |
| Middleware | intelligence | — | `maple/agents/_runtime.py` |
| Structured Generation | intelligence | — | `maple/agents/_runtime.py` |
| Agent Patterns | intelligence | — | `maple/agents/_compose.py` |
| Memory | intelligence | — | `maple/agents/_context.py` |
| Knowledge | intelligence | — | `maple/agents/_context.py` |
| Retrieval | intelligence | — | `maple/autonomy/retrieval.py` |
| Advanced RAG | intelligence | — | `maple/autonomy/retrieval.py` |
| Context and Sessions | intelligence | — | `maple/autonomy/sessions.py` |

### Execution

| Component | Lab panel | Studio shortcut | Standalone entry |
| --- | --- | --- | --- |
| State | intelligence | — | `maple/state/store.py` |
| Workflows | — | [Build → Workflows](studio-workflows.md) | `maple/autonomy/workflow.py` |
| Graph | — | Workbench → Graph lab | `maple/autonomy/graph.py` |
| Graph Designer | — | Workbench → Routes | `python -m maple.designer --help` |
| Orchestrator | — | Workflows | `maple/autonomy/orchestrator.py` |
| Durable | — | Workbench → Run history | `maple/durable/client.py` |
| Time Travel | travel | — | `maple/timetravel/__init__.py` |
| Scheduler | placement | — | `tools/studio_scheduler.py` |
| Agent Pools | placement | — | `maple/durable/pool.py` |
| Task Management | placement | Workflows | `maple/task_management/task_queue.py` |
| Distributed Runtime | placement | Workbench → Distributed | `maple/connect/distributed.py` |

### Integrations

| Component | Lab panel | Studio shortcut | Standalone entry |
| --- | --- | --- | --- |
| Connect | connectors | Workbench → Connect | `python -m maple.connect --help` |
| Adapters | connectors | — | `maple/adapters/__init__.py` |
| MCP | connectors | — | `maple/connect/mcp.py` |
| Messaging Channels | connectors | — | `maple/connect/messaging.py` |
| Skills Hooks and Plugins | — | Workbench → Extensions | `tools/_studio_extensions.py` |

### Applications

| Component | Lab panel | Studio shortcut | Standalone entry |
| --- | --- | --- | --- |
| Bot | applications | Workbench → Eval lab | `apps/maple-bot/src/maple_bot/__init__.py` |
| Workspace | applications | — | `apps/maple-workspace/workspace-sdk.js` |
| Web | applications | Workbench → Web report | `apps/maple-web/src/sdk.ts` |
| Web Network | applications | — | `apps/maple-web/src/network.ts` |

### Quality

| Component | Lab panel | Studio shortcut | Standalone entry |
| --- | --- | --- | --- |
| Observe | — | Operations | `python -m maple.observe --help` |
| Evals | — | Workbench → Evals & Observe | `maple/autonomy/evaluation.py` |
| Test Harness | — | Workbench → Graph lab | `maple/harness/runner.py` |

### Operations

| Component | Lab panel | Studio shortcut | Standalone entry |
| --- | --- | --- | --- |
| Monitoring and Operations | recovery | Operations | `python -m maple.operations --help` |
| Management Studio | settings | Overview | `python -m tools.management_studio --help` |

### Governance

| Component | Lab panel | Studio shortcut | Standalone entry |
| --- | --- | --- | --- |
| Security and Identity | — | Access policy | `tools/studio_directory.py` |
| Governance Guardrails and HITL | — | Review inbox | `maple/security/governance.py` |
