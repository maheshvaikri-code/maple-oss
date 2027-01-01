# Operating a Studio project

[Create or switch projects](studio-projects.md) from the selector below the logo in a project-enabled session.

Use **Browse Studio** on a small screen or the left sidebar on desktop. Type a page name and press Enter to open the first match. Escape clears the search. The sidebar also provides **Ecosystem** for the component directory, **Workbench** for the full collection of tools and **Capabilities** for task lookup. These are utilities, not additional services. Use [the local launcher](studio-ecosystem.md#start-a-private-exercise) for the synthetic lab.

The action you can perform depends on your session and the sources attached by the host. A project author cannot take over a directory administrator's session. Independent review is still required for policy and workflow approvals. Changes in the unified lab disappear when its launcher stops. No provider, messaging account or production credential is needed for this walkthrough.

## Tasks by destination

### Home

| Page | Try this | Result |
| --- | --- | --- |
| Overview | Open a recent workflow | Inspect the recorded tasks in each stage |
| Activity | Enter a run identifier and investigate | Correlate the run, task history and evidence |
| Notifications | Filter the attention queue by source and inspect a proposal | Review the selected change, failed run or expired lease |

### Build

| Page | Try this | Result |
| --- | --- | --- |
| [Agents](studio-managed-agents.md) | Create, clone, version, test, stage and promote an agent with independent review | Inspect pinned releases and usage, scale or roll back replicas, or open the [shared draft and registry](studio-build-agents.md) |
| Agent Playground | [Compare managed previews](studio-playground.md) or run and stage the shared practice agent | Inspect expected and observed outcomes, trace, usage and the offline slot |
| Agent Harness | [Supervise a run](harness-workspace.md) or [run a team exercise](agent-harness.md#management-studio) | Inspect the plan and usage, pause or resume, review archive access and the report separately, then branch an approved run |
| [Graph Designer](studio-graph.md) | Compose, validate, version and simulate in the unified lab. Keep route proposals separate. | Inspect saved versions, differences and run paths |
| Workflows | Create stages and preview the draft | Download the proposal or submit to the attached review lab |
| Prompt Library | Add a template with one `{topic}` and activate a prior revision | Check the active template and retained revisions |
| Tools | Change the lookup permission and run a test | Compare the trace and response with lookup disabled |
| Skills, Hooks & Plugins | Inspect the registry and select extensions | Check declared permissions, owners and readiness |
| Guardrails | Choose a rule and coverage horizon | Examine matching grants and expirations. Use policy review for changes |

### Intelligence

| Page | Try this | Result |
| --- | --- | --- |
| Models & Providers | Select a simulated response style and test | Inspect the result for the shared lab agent |
| Model Gateway | Configure the agent and run a topic | Inspect the chosen route and guardrails |
| Knowledge Bases | Search the access guide | Inspect matching source identifiers |
| Documents | Ingest a unique text, CSV or JSON source | Search for the indexed content |
| Retrieval & RAG | Search, run and evaluate | Review the relationship between hits and cited evidence |
| Memory | Save a note and recall its terms | Inspect matching session notes |
| Context & Sessions | Recall a phrase and inspect retained context | Review the selected agent's disposable session |

### Execution

| Page | Try this | Result |
| --- | --- | --- |
| Running Agents | Filter active leases and inspect an agent | Expired registrations stay excluded, even after clearing search |
| Workflow Runs | Search by task or agent, inspect and export a run | Download identifiers, states and task assignments without input payloads |
| Distributed Runtime | Filter the runtime report | Examine placement and remote worker evidence |
| Worker Pools | Save east and west capacity and test an outage | Inspect bounded assignments, attempts and quarantine |
| Schedules | Set the interval and batch size, pause or resume, then advance once | Inspect virtual time, assignments and the next due minute |
| Tasks & Queues | Filter the queue and drill into a run | Inspect task state and review requirements |
| Durable State | Explore revisions and select an event type | Trace retained state changes in order |
| Time Travel | Replay the fixture, branch with a new budget and compare | Review changes while preserving the original |

### Integrations

| Page | Try this | Result |
| --- | --- | --- |
| Connectors | Choose an operation and check its installation | Compare declared requirements with attached evidence |
| MCP Servers | Run the local inventory check | Inspect the fixture's tool result |
| Channels | Inspect messaging contracts | Verify the available operations and withheld delivery |
| Mailbox | Validate `research#aroora.ai` | Read the structured address and URL-safe form |
| Web Network | Select a topic and exercise a simulated peer | Verify the independent review stop before release |
| Adapters | Check adapter contracts | Inspect reported integration evidence without delivery |

### Applications

| Page | Try this | Result |
| --- | --- | --- |
| MAPLE Bot | Run an offline policy question | Review the answer returned by the local Bot implementation |
| MAPLE Workspace | Ask a question about a synthetic document | Inspect the supporting source and agent stages |
| MAPLE Web | Set a budget and delivery deadline for three local offers | Review the result without modifying a page or placing an order |
| Web Fleet | Load a local Web Observe report and filter trace grades | Inspect unverified evidence locally, without uploading it |

### Quality

| Page | Try this | Result |
| --- | --- | --- |
| Observe | Filter errors and expand a trace | Review spans, parent relationships and retained usage |
| Evals | Switch evaluation dimensions | Compare available agent and workflow scores |
| Test Harness | Validate a graph or exercise the offline harness | Inspect validation errors and the execution report |
| Benchmarks | Set a quality target and group by agent or workflow | Compare measured quality to the target. Missing scores stay unassessed |
| Cost & Tokens | Switch the chart metric and time window | Compare token and cost observations against coverage |

### Operations

| Page | Try this | Result |
| --- | --- | --- |
| Infrastructure | Sample sources or inspect the attached Control Center | Check reachability or use the separately authorized fleet actions |
| Health | Run Check health and refresh | Inspect active leases, open incidents, reconciliation and source retries |
| Incidents | Choose a run and inspect the incident | Investigate its task evidence and recovery guidance |
| Recovery | Supply two local evidence manifests and compare | Filter differences without replacing any live state |
| Backups | Back up synthetic history and verify a restored copy | Check integrity of the original and latest branch |
| Deployment | Check readiness, test the staged agent or revert | Review the isolated slot. Production deployment stays blocked |

### Governance

| Page | Try this | Result |
| --- | --- | --- |
| Organizations | Filter the current organization by evidence source | Inspect scoped agents, workflow records and policy counts |
| Users & Roles | Filter published grants by role | Inspect matching permissions and expiry. Membership management requires the directory |
| Authentication | Verify the active session | Recheck the signed-in scope and sign-in method |
| Access Policies | Draft a grant or rule and review the difference | Submit it to another reviewer |
| Human Approvals | Inspect a proposal or open the workflow queue | Review exact input under the required separate authority |
| Audit Logs | Select a policy node and export counts | Inspect allow and deny totals without paths or request payloads |
| Compliance | Review published policy evidence | Identify coverage requiring follow-up. This is not a certification |

### Settings

| Page | Try this | Result |
| --- | --- | --- |
| Environments | Check for changes | Compare the current connection with the most recent host snapshot |
| Secrets | Filter bindings by status | Inspect missing or expiring metadata. Only synthetic connectors permit lifecycle changes |
| Quotas | Set the work limit or pause new work | Inspect usage and remaining units |
| Feature Controls | Confirm or reverse a lab feature change and filter the attachment inventory | Check the resulting command availability and host configuration |

## Try a scheduling change

In a new author lab, open **Execution → Worker Pools**. Save one east slot and two west slots. Under **Schedules**, set five jobs every 15 minutes with pause off. Save, then advance the schedule once. Check that the virtual clock reached minute 15 and the next batch is due at minute 30. Inspect the assignments across waves. The clock moves only when an author advances it.

In **Settings → Feature Controls**, disable Scheduling and confirm. Reopen Schedules and check why placement is unavailable. Re-enable Scheduling to continue. These controls apply to [Ecosystem lab commands](studio-ecosystem.md#operate-from-a-terminal). Other Workbench tools, independent administrators and real services keep their own policies.

## Interpreting results

A registration with a current lease may be idle. The workspace snapshot samples 100 registrations and 50 recent runs. A missing source is distinct from a measured zero. The lab retains one latest command result and a bounded activity journal. A new command from another tab can change the shared revision. On a conflict or missing response, refresh and review the result before intentionally resubmitting. Leaving a view can discard unsaved fields.

See the [component guide](studio-ecosystem.md), [administration guide](studio-identity.md), [verification record](qa/studio-actions.md) and [original inventory](studio-capabilities.md).
