# MAPLE Management Studio

[Ecosystem guide](studio-ecosystem.md) · Search 50 areas, open existing tools, run the disposable agent lab and use the local CLI.

See [Studio 29](studio-29.md) for incident investigation, historical trends, extension governance and the separate workflow review lab. See the [Workbench guide](studio-workbench.md) for history, evaluation, integration and recovery tools. See the [enterprise inventory and pending work](studio-capabilities.md) for the capability finder, theme toggle and agent-to-run investigation.

Use the [project selector](studio-projects.md) below the logo in the unified lab or persistent local project launcher. Each tab operates in one organization, project and environment. The original single-project console keeps its fixed binding. It uses real database reads and the existing
[governance approval workflow](governance-ops.md). No public service, browser
extension permission or database migration is required.

~~~mermaid
flowchart LR
  A[Author browser] -->|Session key| B[Local author process]
  C[Reviewer browser] -->|Separate key| D[Local reviewer process]
  B -->|Submit| P[(Tenant proposals)]
  D -->|Review and decide| P
  P -->|Atomic publication| W[(Policy authority)]
  B -->|Read only| T[(Workflow runtime)]
  D -->|Read only| T
  W -->|Versioned decisions| R[Aggregate evidence]
~~~

[Light preview](qa/studio-light.png) · [Dark preview](qa/studio-dark.png) · [Verification record](qa/management-studio.md)

## Navigate by task

The Studio sidebar groups **59 destinations** by task. Choose a group or type part of a name into **Find a page**. Enter opens the first match and Escape clears the filter. On a small screen, open **Browse Studio** first. Find Workbench, Ecosystem and Capabilities under **Project tools** in the same sidebar. The [page guide](studio-actions.md) lists a task and expected result for each destination.

| Group | Destinations |
| --- | --- |
| Home | Overview, Activity, Notifications |
| Build | Agents, Agent Playground, Agent Harness, Graph Designer, Workflows, Prompt Library, Tools, Skills, Hooks & Plugins, Guardrails |
| Intelligence | Models & Providers, Model Gateway, Knowledge Bases, Documents, Retrieval & RAG, Memory, Context & Sessions |
| Execution | Running Agents, Workflow Runs, Distributed Runtime, Worker Pools, Schedules, Tasks & Queues, Durable State, Time Travel |
| Integrations | Connectors, MCP Servers, Channels, Mailbox, Web Network, Adapters |
| Applications | MAPLE Bot, MAPLE Workspace, MAPLE Web, Web Fleet |
| Quality | Observe, Evals, Test Harness, Benchmarks, Cost & Tokens |
| Operations | Infrastructure, Health, Incidents, Recovery, Backups, Deployment |
| Governance | Organizations, Users & Roles, Authentication, Access Policies, Human Approvals, Audit Logs, Compliance |
| Settings | Environments, Secrets, Quotas, Feature Controls |

**Build → Agents** offers a [managed catalog](studio-managed-agents.md) for disposable deployments with separate author and reviewer controls, alongside the existing practice draft and registration list. **Build → Workflows** opens the authoring tool for authors. **Execution → Workflow Runs** opens existing runs. **Running Agents** filters registrations to active leases. Use **Build → Agents** to include expired registrations. Notifications summarize the current policy, run and registration samples. They do not send messages.

Several destinations share a reporting source or a disposable exercise. For example, Benchmarks opens comparisons, Web Fleet opens browser evidence, Secrets opens binding metadata and Compliance opens retained policy counts. Directory changes still require a separate administrator session. A project session shows only its own signed-in scope. Feature Controls reports host attachments and lets synthetic lab authors change scheduling, application and staging availability. Production deployment, raw credentials and additional administration rights remain outside this interface.

[Light preview](qa/studio-actions-light.png) · [Dark preview](qa/studio-actions-dark.png) · [Verification](qa/studio-actions.md)

## Choose a sign-in method

The commands below use development session keys. For username, password and authenticator access run `python -m tests.studio_lab --local`. The [identity guide](studio-identity.md) covers enrollment, MFA, OIDC sign-in and session revocation.

## Try the disposable lab

From a checkout, use Python 3.12 with the durable and security extras and
PostgreSQL 17 command line tools on PATH. Run as a non-root user on a private
machine. Start `python -m tests.studio_lab` in a private terminal. It creates
a temporary PostgreSQL cluster with no TCP listener, registers four workers,
submits workflows, and prepares a synthetic tenant. The terminal displays
the two role-specific URL and session key pairs. Keep that output private.
Open the author URL in a private browser profile and enter the corresponding
key. Open the reviewer URL in a separate private profile. Press Enter in the
terminal to close both lab servers and clean up the disposable cluster.

The lab uses restricted synthetic database logins on a trusted local socket.
It simulates two people on one machine. Use separately controlled machines
and credentials for actual independent approval. Never send keys, screenshots
or drafts through chat. Closing a tab does not stop the process.

## Walk through an access change

1. In the author session, open **Workflows** and select **View run** to see recorded tasks. Check **Agents** for their registered capabilities.
2. In **Access policy**, select **Offboard mira** to remove that synthetic subject’s grants across clients. Use **Review draft** to check every removal before selecting **Submit proposal**. Unsubmitted edits stay in memory and disappear when the page reloads.
3. In the reviewer session, refresh **Review inbox**, inspect the new proposal and expand **Full proposal**. Confirm approval only after checking the version and every change. A rejection leaves the current policy intact.
4. Refresh **Access policy** to verify the new version and remaining grants. In **Audit**, select **Export JSON** to download node totals. The file does not contain a review history.

~~~mermaid
sequenceDiagram
    actor A as Author
    participant S as Local Studio
    participant P as Policy database
    actor R as Reviewer in separate Studio
    A->>S: Review local draft
    S->>P: Submit against current version
    R->>P: Inspect proposal and confirmation
    alt Approved and still current
        R->>P: Confirm exact change
        P-->>A: New version on refresh
    else Rejected or stale
        P-->>R: No policy replacement
    end
~~~

Studio normally checks for changes every 30 seconds while the tab is visible and no draft or dialog is open. On a connection failure, check the last update time and refresh before retrying a write. Verify the review inbox first if the result was uncertain. A conflict requires a fresh comparison. If Studio reports a precision limit, use the [operator CLI](governance-ops.md) to inspect the original values. Studio refuses integers outside the exact JavaScript range.

## Configure an operator

Set up a dedicated tenant database with a current policy, proposal tables
and restricted operator logins per the [operator guide](governance-ops.md).
Use one process per identity. Keep the database owner and listener credentials
out of Studio. The browser never receives a database password.

The reporting account needs schema usage and SELECT on only the following
columns in the policy database. The runtime reader needs schema usage and
SELECT on the listed columns in its own database. Restrict the runtime
database to the tenant. A workspace filter alone cannot protect a shared
database against a compromised database login.

| Schema and table | Columns |
|---|---|
| maple_policy.state | tenant, retention |
| maple_policy.decisions | node, allowed, recorded |
| maple_policy.changes | id, author, base, approved, expires |
| maple_v1.events (optional revision history) | run_id, revision, kind, occurred_at |
| maple_v1.agents | workspace, agent_id, capabilities, expires_at |
| maple_v1.runs | workspace, run_id, workflow, state, created_at and optionally version for Incidents |
| maple_v1.tasks | run_id, name, stage, state, agent_id and optionally generation for Incidents |

Configure MAPLE_PG_DATABASE, MAPLE_PG_USER and the existing MAPLE_PG_SOCKET
or verified TLS settings for the operator. Supply MAPLE_REPORT_USER and
MAPLE_REPORT_PASSWORD for the reporting login on that same database.
Set MAPLE_RUNTIME_DATABASE, MAPLE_RUNTIME_USER and MAPLE_RUNTIME_SOCKET
or MAPLE_RUNTIME_HOST, MAPLE_RUNTIME_PORT, MAPLE_RUNTIME_CA and
MAPLE_RUNTIME_PASSWORD for the separate workflow reader. Supply secrets
through a local secret manager. Passwords are unnecessary for the isolated
socket fixture.

~~~sh
python -m tools.management_studio --tenant northstar --workspace procurement --role author
~~~

Use --role reviewer for the separately provisioned reviewer. Connect only
through the exact 127.0.0.1 URL printed by the process. Never proxy, forward,
embed or share it. Use a trusted private profile without third-party
extensions. Keep the terminal secure. Stop with Ctrl+C to invalidate the
session key. A new process generates a new key.

## Interpret the data

The topology shows registered capabilities and lease status. A current
lease does not establish that an agent can complete work. Workflows show
recorded execution stages and assigned agents. Stages appear as tasks
materialize. These are execution records, not a speculative future graph.
The snapshot is bounded to 100 registrations, 50 runs and 100 unexpired
proposals. Workbench reads additional run pages and optional revision history. Refresh after changes. Counts from separate reads can differ
when an operation commits during refresh.

An audit download includes aggregate node decisions only, plus context
for the reporting window. Counts can include preflight refusals. They
cannot prove completion of a workflow or compliance with a regulation.
Keep reports restricted, use opaque node names and expire downloads per
site policy. No browser history or local storage is required to review.
