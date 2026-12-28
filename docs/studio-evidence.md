# Studio 27 · Compare, inspect and build

Open **Workbench** in an authenticated workspace. Directory administrators use a separate console. Existing sign-in modes, policy decisions and production permissions stay unchanged.

## Reproduce locally

From the checkout, with the [Studio prerequisites](management-studio.md), run this in a private terminal.

~~~sh
python -m tests.studio_lab --workbench
~~~

Keep the terminal private. It displays both author and reviewer session credentials. Open each printed loopback URL in a separate private profile and use its matching key. Close the process input to stop the lab. This mode does not issue a workflow approval credential.

| View | Operator task | What the result means |
| --- | --- | --- |
| Comparison | Check the previous and current 15 minutes. Look for changes in scores, sample counts, errors, tokens, latency and cost. | A single read of the configured Observe ledger covers both windows. Partial retention or a missing score limits comparison. Events use the producer's timestamp. A score drop is an investigation signal, never an automatic deployment decision. |
| Campaign | Inspect the four synthetic cases. Open the mismatch and check its durable events. | Two local worker registrations share one worker login and execute fixtures concurrently in the lab process. A completed job can have a failed evaluation. A second collection of the same batch must add zero outcomes. No run payload, raw model output or private case data is returned. |
| Installed | Search for inventory and compare enablement and local limits against the catalog. | Manager state describes the bound workspace installation. A closed circuit alone cannot establish provider availability. The lab uses local synthetic operations. |
| Builder | As author, name and order steps, validate the definition, simulate a cost limit and export JSON. | Only a validated linear definition can be exported. Changing the draft invalidates old validation. The simulation uses synthetic one-unit steps. No worker receives the draft. |

[Comparison preview](qa/studio-27-comparison.png) · [Builder preview](qa/studio-27-builder.png)

## Attach an installed operations view

A trusted embedded host that already owns the workspace manager can construct `Installed(tenant, workspace, manager)` from [the private adapter](../tools/_studio_connect.py) and pass it as `installed=` to [StudioData](../tools/_studio_data.py). The manager enforces its tenant. The host must attest workspace exclusivity because ConnectorManager does not independently track a workspace. Never bind a mixed workspace manager. The standard CLI leaves this source unconfigured. Studio does not discover external managers or request their credentials.

Choose **Refresh installation** after a change in the host. The operation count and revision come from that manager. Check actor counts, configured calls per window, concurrency, failure limits and circuit state. Disabled operations are still visible. Provider behavior must be verified separately. The dashboard never probes a provider.

## Read boundaries

- The Connect catalog lists built-in contracts. Installed reads a dedicated in-process ConnectorManager supplied by the host. A null response means no binding. A configured empty manager has zero operations. The projection is bounded to 128 operations and omits credentials, principal names, allowed values and raw audit records. It grants no install, rotation or execution rights.
- Observe uses the workspace-dedicated ledger configured at startup. The older window covers (now minus 30 minutes, now minus 15 minutes], the newer covers (now minus 15 minutes, now]. Exact boundary events appear once. Groups are limited to 20 names per dimension. Overall counts cover the complete accepted windows. Never combine unrelated tenant data in a ledger.
- The evaluation exercise uses the existing durable evaluation adapter and its replay ledger. It runs before the lab opens. The lab also emits a synthetic Observe event per campaign result for [Timeline](studio-governance.md). This exercise does not prove geographic failover or authorize remote production campaigns.
- Drafts stay in page memory until exported. Keep inputs synthetic. Refresh or navigation discards edits. For conditionals and fork/join use [Routes](studio-governance.md). For guarded replay and version history use [Graph Designer](graph-designer.md).

~~~mermaid
flowchart LR
    UI[Workbench] --> Check[Session and workspace scope]
    Check --> Compare[Observe comparison]
    Compare --> Ledger[(Dedicated Observe ledger)]
    Check --> Installed[Installed operations]
    Installed --> Manager[Bound Connect manager]
    Check --> Campaign[Campaign results]
    Campaign --> Timeline[Scoped revision history]
    Author[Workspace author] --> Builder[Visual builder]
    Builder --> Sandbox[Validation and simulation]
    Builder --> Export[Local JSON export]
~~~

~~~mermaid
sequenceDiagram
    participant L as Lab launcher
    participant DB as PostgreSQL
    participant W as Two worker registrations
    participant C as Evaluation ledger
    participant S as Studio
    L->>DB: Submit fixed campaign manifest
    W->>DB: Claim and complete independent cases
    L->>DB: Collect identified outcomes
    L->>C: Record in manifest order
    L->>C: Replay identical frames
    C-->>L: Zero new results
    L->>S: Supply scoped case receipts
    S->>DB: Read revision history by workspace and run
~~~
