# Studio 28 · Investigate a run and prepare a workflow for review

[Inventory](studio-capabilities.md) · [Local verification](qa/studio-28.md) · [Decision](adr/246-studio-28.md)

Start the [disposable Workbench lab](studio-evidence.md#reproduce-locally) with local PostgreSQL tools and the durable extra on an unprivileged POSIX account.

~~~sh
python -m tests.studio_lab --workbench
~~~

Use the printed loopback address and matching session key in a private browser profile. Keep the terminal private. Use separate profiles for author and reviewer. Close process input to stop the lab and discard its stores. Downloaded files survive shutdown.

## Investigate a failed evaluation

Open **Workbench → Campaign**, copy the run UUID for the intentional mismatch, then paste it into **Timeline** and choose **Investigate run**. Alternatively choose a recent run in Timeline. Expect a completed execution, a failed evaluation and an Observe workflow report with status ok and score 0%. A worker can complete a check that detects the wrong answer.

~~~mermaid
sequenceDiagram
    actor Operator
    participant Studio
    participant Durable as Workspace database
    participant Observe as Dedicated ledger
    participant Campaign as Lab receipts
    Operator->>Studio: Investigate canonical run UUID
    Studio->>Durable: Check access and read scoped revisions
    alt No visible revisions
        Studio-->>Operator: No revisions
    else Visible run
        opt Evaluation workflow with lab campaign
            Studio->>Campaign: Match exact run UUID
        end
        opt Observe attached
            Studio->>Observe: Match trace UUID and workflow
        end
        Studio-->>Operator: UTC timeline and separate evaluation outcome
    end
~~~

The latest 100 revisions and 100 matching reports are selected independently. Observe events are reported telemetry. Their clocks and provenance can differ from durable events. The view never infers identity from time or worker name. Missing telemetry, zero matches and a read failure are different states. For independent durable evidence during an Observe outage, use Run history. The lab records campaign observations at collection time.

## Inspect the host

| View | How to use it | Trust boundary |
| --- | --- | --- |
| Extensions | Filter tools, hooks or plugins, expand Inspect and add entries. Select the approval-gated plugin and add before_tool to clear the warning. Choose one release per plugin. | A temporary selection checks declared metadata. The host must verify access, credentials and actual hook behavior. Nothing installs or runs. |
| Distributed | Check the revision, attachment to this worker, enablement, actor count, health, circuit, in-flight count and optional credential status. Refresh after host changes. | A real manager is read-only. Unavailable bindings provide no evidence of installation. An empty bound manager has zero operations. |
| Disposable author lab | Disable the synthetic operation, confirm, enable it again, then rotate and revoke the generated credential. Check each result through refresh. | Only the fixed synthetic operation is eligible. The browser cannot supply a target, alias or credential. A reviewer can inspect results. Stale requests require refresh. After an unconfirmed change, inspect state before deciding what to do. |

![Synthetic connector state](qa/studio-28-distributed.png)

Trusted embedders can pass private bindings to [StudioData](../tools/_studio_data.py). Dedicate each registry, manager tenant partition and Observe ledger to a single workspace. The host owns that isolation. The normal CLI leaves both new bindings absent.

- Pass [Extensions](../tools/_studio_extensions.py) as `extensions=` with the tenant, workspace, ToolRegistry, tuple of declared hooks, ConnectorCatalog and tuple of approved public names. Up to 128 skills and 128 plugin entries are displayed. Supported declarations are before_tool, after_tool and on_error.
- Pass [Distributed](../tools/_studio_distributed_connect.py) as `distributed=` with the tenant, workspace and DistributedConnectorManager. Optionally supply a CredentialStore and operation-to-alias mapping privately. Up to 128 operations are displayed. Host reports can still scan larger inventories. The [synthetic change implementation](../tests/_studio_connect_lab.py) lives in the test fixture.

## Prepare a proposal

![Conditional route editing](qa/studio-28-routes.png)

1. As author, open **Builder** for ordered steps or **Routes** for a conditional choice or parallel branches with a join. Enter unique node names and inspect the path preview.
2. Validate the workflow. An edit invalidates the previous check. Select **Prepare for review**, enter a release version and choose **Prepare proposal**.
3. Verify tenant, workspace and policy version. Download the proposal before leaving. Keep it private. The JSON envelope contains a manifest string and its SHA-256 digest. Hash the UTF-8 bytes of the decoded manifest string without reformatting. Parse its definition string to inspect the exact validated graph.
4. Have an independent reviewer verify scope, current policy, graph, release version and runtime bindings before any separate deployment decision. The digest detects differences against a trusted copy. Anyone can recompute it. The proposal supplies no signature, approval, executable handler or deployment authority.

~~~mermaid
flowchart LR
    Builder --> Validate[Author sandbox]
    Routes --> Validate
    Validate -->|Valid draft| Prepare[Revalidate and bind scope]
    Prepare --> Export[Manifest and digest]
    Export --> Review[Independent offline review]
    Validate -->|Edit| Draft[Validation required]
~~~

Browser verification runs with `node apps/maple-web/tests/studio-governance.mjs` from the repository root after installing the existing Web dependencies and Chrome. No external provider, production credential, remote campaign or deployment is required.
