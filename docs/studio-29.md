# Studio 29 · Investigate incidents and review synthetic workflows

[Inventory](studio-capabilities.md) · [Decision](adr/247-studio-29.md) · [Test record](qa/studio-29.md)

Start with the [Workbench prerequisites](studio-evidence.md#reproduce-locally). Run one profile at a time. Each profile creates disposable local data and prints private loopback addresses with session keys. Keep those keys out of URLs, screenshots and logs. Use separate browser profiles for each role. Closing process input ends the exercise.

## Reading status colors

Studio keeps red-orange for primary actions and selection. Green marks successful steps and approvals. Yellow marks waiting or attention. Blue shows work in progress, trend bars and changes without an implied judgment. Red marks failures, rejected proposals and uncertain effects. Gray covers unclassified states. Read the accompanying text for the exact status. Approval and execution have separate outcomes.

In Comparison, signed differences show direction. Higher quality and fewer errors, unpriced calls or milliseconds of p95 latency are favorable. Traffic, token and cost changes remain informational because their interpretation depends on workload and budget.

![Status labels in the run queue](qa/studio-29-status.png)

## Investigation

~~~sh
python -m tests.studio_lab --workbench
~~~

In **Workbench → Incidents**, inspect the supplier notice. Check its workflow version, task, generation, agent and configured node before reviewing the durable revisions. The lab worker stopped with an uncertain effect. An authorized operator must match an independent provider receipt before any retry. The queue also separates approvals and failures. None of these actions can approve, reconcile, restart or restore a production run.

To inspect a completed run, open **Timeline**, select its UUID and choose **Open task details**. Verify the evaluation outcome separately from workflow execution. A configured node comes from a host mapping by workspace, workflow, version and task. A missing mapping stays unknown. Task generation counts do not include a history of individual attempts.

The dashboard shows up to 50 runs in each incident state. Detail reads up to 100 tasks, 100 revisions and 100 linked Observe events. Different sources can change while reading. If the latest revision changes during inspection, refresh for a consistent view. Keep the runtime reporting login read-only. Incidents additionally needs access to the version column on maple_v1.runs and generation on maple_v1.tasks. See [reporting permissions](management-studio.md).

~~~mermaid
flowchart LR
    History[Timeline] --> Detail[Run evidence]
    Incidents --> Detail
    Detail --> Durable[Scoped workflow, version and tasks]
    Detail --> Nodes[Configured node mapping]
    Detail --> Ledger[Exact workflow and trace match]
    Detail --> Cases[Evaluation receipts]
    Detail --> Guidance[Read-only recovery guidance]
~~~

![Read-only incident queue](qa/studio-29-incidents.png)

## Historical evidence

Open **Trends** and select a rolling hour, day, week or 30 days. Filter by exact agent and workflow identifiers. Each interval includes its end and excludes its start. The dedicated Observe ledger limits the available history. A retention cutoff can leave partial buckets. A blank range provides no evidence of historical availability. Check timing, evaluation, usage and pricing coverage before comparing totals. Cost is in nano-USD. Large integer counts are transported as decimal strings.

![Observe cost trend and reporting coverage](qa/studio-29-trends.png)

## Extension review

Inspect both releases of sample.lookup in **Extensions**. The lab host approved 1.0.0 and withheld approval from 1.1.0. Select the approved release and the before_tool hook. Check that a missing owner, permission declaration, approval or exact version pin blocks readiness. Conflicting declarations withhold the corresponding metadata. Review does not grant permissions or install anything.

An embedded host may supply a tuple of [ExtensionPolicy records](../tools/_studio_extensions.py) via the private Extensions binding. Use public identifiers only. A permission tuple describes declared requirements. An empty tuple explicitly declares no permissions. An omitted tuple means unknown. Approval applies only to a specific plugin version. These declarations cannot prove that an external system enforces them.

## Synthetic human review

~~~sh
python -m tests.studio_lab --submissions
~~~

1. Sign in as author, open Builder or Routes and validate the draft. Prepare a proposal with a release version and inspect its digest. Choose **Submit to lab**.
2. Sign in separately as reviewer and open **Submissions**. Inspect the definition, workspace, version and SHA-256 digest. Compare against the independently obtained proposal. The synthetic handler chooses the first declared conditional route. No supplier, model, browser or external tool is invoked.
3. Enter the separate review key and approve or reject. Approval invokes the in-memory MAPLE graph runtime with fixed handlers. Check the decision and execution result separately. An approved workflow can fail. A completed run reports its run ID and completed nodes. The author may withdraw a pending proposal. A rejected or withdrawn release cannot be reused.
4. After any lost response, refresh and inspect the record. Do not submit a different draft under the same release. A changed policy requires a fresh review under a new release version.

~~~mermaid
sequenceDiagram
    participant A as Lab author
    participant Q as In-memory submissions
    participant R as Lab reviewer
    participant G as Offline graph runtime
    A->>Q: Submit validated definition and digest
    Q->>Q: Rebuild proposal in current scope
    R->>Q: Inspect exact definition
    R->>Q: Decide with independent key and digest
    Q->>Q: Verify role, policy and pending state
    alt Approved
        Q->>Q: Consume decision
        Q->>G: Run fixed synthetic handlers once
        G-->>Q: Execution status and completed nodes
    else Rejected
        Q-->>A: Terminal rejection
    end
~~~

Builder supports a direct chain. Routes supports one choice of 2 to 62 distinct terminal paths or one parallel fork of 2 to 8 branches with a terminal join. Switching a longer conditional draft to parallel retains the paths and blocks validation until it fits. Only bounded version 1 graphs with up to 64 nodes and no initial inputs, subgraphs, custom step limits or required stages qualify. Only selector writes are supported. The queue retains up to 32 proposals for the life of one lab process. Five invalid key attempts lock review until the lab is restarted. The launcher prints both session keys and the review key in one trusted terminal. This tests separation of roles without proving independent credential custody. Process exit discards all decisions. No production launcher enables submission, durable scheduling, recovery or real execution.
