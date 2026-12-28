# Management Studio workbench

[Studio 27](studio-evidence.md) adds Comparison, Installed, Campaign and an author-only visual Builder. The campaign and local connector fixtures use a separate lab mode.

Use the private [Studio setup](management-studio.md). Sign in to a workspace and check tenant, workspace and role before inspecting any run. Directory administration stays in a separate session. Never forward the loopback listener or share the launch output.

## Investigate an interrupted workflow

1. Open **Workbench** and select **Awaiting approval** or **Uncertain effects**. These filters run against the workspace database, including runs older than the Overview snapshot. Use the page controls to investigate older runs. A run can leave a queue between requests.
2. Inspect recorded stages, task assignments and revision history. The event projection excludes principals, reasons, inputs and outputs. A missing history grant can leave the event list unavailable even when tasks are readable. On the dedicated reporting account, event history uses SELECT on only run_id, revision, kind and occurred_at from maple_v1.events. Never supply owner credentials to the browser service.
3. For uncertain work, preserve the workspace and run ID. Have the authorized operator compare the external provider receipt with the exact task and effect before any retry. Studio cannot issue a resolution or repeat the effect. Policy review stays in **Review inbox**.
4. Use **Operations** for service health. A recent trace with a matching workflow name alone does not prove it belongs to this run.

## Exercise the approval path locally

Run the following from the checkout with the durable extra and local PostgreSQL binaries available.

```sh
python -m tests.studio_lab --workflow-review
```

The launcher creates disposable identities and prints private launch material. The reviewer session key and workflow approval key are independent. This single-process exercise tests a second credential and database role. Anyone who sees the entire launch output has both keys. It cannot establish independent human custody. Never use production credentials. Keep the process input open during the exercise and close it to stop.

On the reviewer endpoint, sign in using the reviewer session key. Inspect the pending purchase-release run, verify its version, revision, current stage and tasks, then use the separate approval key. Reload the queue and inspect the run history. Only a matching pending revision can transition. An uncertain supplier-notice must remain in reconciliation. If the response is lost, inspect the current state before doing anything else. No production launcher loads the approval implementation.

## Operational limits

The workspace binding comes from server configuration. Ensure the reporting login, workflow workspace and Observe ledger belong exclusively to the intended tenant. Studio cannot infer ownership of external resources from a workspace name. Credential issuance, service enrollment, automated disaster recovery and production promotion remain operator responsibilities.

## Evals and Observe

**Evals & Observe** groups recorded events by agent or workflow for the most recent 15 minutes. It uses the [Observe aggregation rules](../maple/observe/analytics.py). Each row shows the scored sample count and mean score, errors, p95 latency of timed events, token usage, cost in nano-USD and missing rates. A zero score is a measurement. Missing scores and incomplete model totals remain unknown. Events with no workflow identifier cannot be grouped by workflow. A partial retention window is labeled. Check the source status and sample time, then select **Inspect traces** to open Operations. Use the header refresh for a new sample. No cross-window sums or inferred run correlations.

![Workflow evaluations in a synthetic workspace](qa/studio-workbench-evals.png)

**Eval lab** is for workspace authors. Provide synthetic expected and observed text, then comma-separated expected and observed tool names. MAPLE compares exact output and tool order without invoking tools. The optional Bot preview uses the built-in corpus from the installed MAPLE Bot package. The preview never accepts a filesystem path. For a checkout with the Bot package outside the environment, run the lab with the repository's own package on the Python path.

```sh
PYTHONPATH="$PWD/apps/maple-bot/src" python -m tests.studio_lab --workflow-review
```

## Design and integration checks

| View | What to try | Limits |
| --- | --- | --- |
| Graph lab | As author, edit the version 1 JSON and validate it. Simulate the example with a two-unit budget and again with one unit. Run the five built-in scenarios. | In-memory only. Changing sections or refreshing discards the draft. The path simulation handles up to 64 direct steps without handlers or real side effects. The scenarios are independent of the draft. Use [Designer](graph-designer.md) for version history and guarded replay. |
| Connect | Search the 195 built-in operation contracts for WhatsApp, Telegram, family or category. Check fields and approval requirements. | No provider contact, discovery of private deployments, credentials, installation or message sending. Use the [Connect console](connect-phase9.md) for authorized operations. |
| Web report | Choose a [MAPLE Web](../apps/maple-web/) Observe JSON export. Inspect workflow, status, grade and duration. | Local file preview, up to 128 KiB and 50 traces. Selected summary fields are checked. Provenance and supplied grades remain unverified. No active page access, upload or merging with workspace data. |
| Mailbox | Check a synthetic address such as `research#aroora.ai` and inspect the structured address and URL component. | Syntax only. No inference of domain trust, mailbox ownership or delivery. |
| Recovery | Select reference and restored v1 exports produced by [durable evidence](../maple/durable/evidence.py). Supply the lowercase SHA-256 for each from independent records. | Sends both exports to the private Studio process for a canonical byte comparison scoped to the current workspace. Limit 16 KiB each. No raw records, database connection to the restore target, promotion, fencing or writes. |

## Data flow

~~~mermaid
flowchart LR
    UI[Workbench] --> Session[Private authenticated Studio]
    Session --> Scope[Tenant and workspace check]
    Scope --> Runs[Read-only reporting]
    Scope --> Observe[Observe aggregates]
    Scope --> Tools[Catalog and offline checks]
    Scope --> Author[Author-only fixtures]
    Lab[Disposable reviewer] --> Key[Separate approval key]
    Key --> DB[Database revision check]
    DB --> Receipt[Recorded approval]
    UI --> File[Local Web report preview]
~~~

~~~mermaid
sequenceDiagram
    participant R as Lab reviewer
    participant S as Studio
    participant D as Disposable database
    R->>S: Inspect pending run
    S->>D: Check role, workspace and pending state
    D-->>R: Version, revision and stage tasks via Studio
    R->>S: Confirm run and revision with separate key
    S->>D: Approve as workflow reviewer
    alt Current pending revision and distinct submitter
        D-->>S: Record approval and advance revision
        S-->>R: Refresh queue
    else Stale, repeated or uncertain
        D-->>S: Refuse transition
        S-->>R: Recheck current state
    end
~~~
