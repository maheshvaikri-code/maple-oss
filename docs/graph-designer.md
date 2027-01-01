# MAPLE Graph Designer

For project history, visual composition and path comparison inside Management Studio, see [Build → Graph Designer](studio-graph.md).

Build and review a typed graph on your own machine. The designer is a private development tool. It validates against [guarded distributed admission](distributed-guardrails.md) and uses [Harness](guardrail-integrations.md) to run synthetic fixtures. It has no live handlers, provider credentials, publishing controls or production database connection.

## Open a workspace

Run from the feature checkout or an installed wheel using Python 3.11 or newer.

```sh
python -m maple.designer
```

Keep this terminal open. Open the editor link it prints in a local browser. The auditor link gives read-only access. Use separate private browser profiles to check both roles. Press Ctrl+C to stop the server and invalidate both links. The default workspace is temporary. For persistence, choose a private directory with restricted permissions and supply an explicit path.

```sh
mkdir -m 700 "$HOME/maple-design"
python -m maple.designer --store "$HOME/maple-design/invoices.sqlite"
```

The server binds only to IPv4 loopback and chooses an available port. The links are bearer credentials for one server session. Do not share them in screenshots, logs or issue trackers. The client removes the fragment on entry. Reopen the original link if the session is lost. Do not proxy the listener or expose it on a network. Use one trusted workspace per server. Both roles can read entire definitions, including rule operands. Keep secrets and real business data out of the workspace.

## How the pieces fit

```mermaid
flowchart LR
    Editor[Editor] --> Canvas[Browser draft]
    Canvas --> API[Loopback role check]
    Auditor[Auditor] --> API
    API -->|read| History[(Version and run history)]
    API -->|editor writes| Compiler[Graph and policy validation]
    Compiler -->|append if current| History
    History -->|saved version| Harness[Offline simulation]
    Harness -->|coverage and decisions| History
```

```mermaid
sequenceDiagram
    participant E as Editor
    participant S as Studio
    participant H as Harness
    participant A as Auditor
    E->>S: Validate graph and policy
    E->>S: Save draft based on current revision
    S-->>E: Immutable version
    E->>S: Simulate version with fixtures
    S->>H: Load pinned definition
    H-->>S: Status, coverage and decision codes
    A->>S: Inspect run and original version
    S-->>A: Read-only result
```

## Permissions

| Action | Editor | Auditor |
|---|---|---|
| Read definitions and compare versions | Yes | Yes |
| Inspect simulation reports | Yes | Yes |
| Validate and save new versions | Yes | No |
| Run synthetic fixtures | Yes | No |
| Execute live tools or change running work | No | No |

The server checks the session on every API request. A role supplied in JSON cannot grant access. Browser edits are local until saved. Each save appends a new version. A stale editor must reload the latest version before saving. The server never replaces an earlier definition.

Simulation accepts flat synthetic inputs and per-node outputs. It records the pinned version, route coverage, result, approval count and policy evaluation codes. It does not save fixture values. A review pause and the subsequent approved evaluation can both appear in the timeline. An attempted edge may still fail before its checkpoint commits. Coverage groups labels with the same source and destination. A synthetic approval grants no authority on real runs.

## Try the invoice workflow

1. Open the editor on an empty store. **Invoice Review** starts as an unsaved draft. Select a card to see its routing, declared effects and applicable policy. Inspect **Issue Payment** to see the approval and denial rules.
2. Select **Validate**, then **Save version**. Both actions check the full graph, policy and effect bindings. A save requires the current base version.
3. Choose **Simulate** and keep the default amount of 12500. The clear route reaches the payment guard and pauses at the 10000 threshold. Run again with **Grant synthetic approvals**. Both results are available under **Runs**.
4. Change the risk output to `"flagged"` in a new simulation to exercise manual review. To test a failed operation, choose a node error in the fault menu. Outage and revocation are also synthetic.
5. Edit **Large Invoice** to raise the threshold, apply the changes and save again. Under **Versions**, compare the two snapshots. **Runs → Inspect pinned version** shows the earlier threshold even after the change. Inspecting a run or comparing versions preserves the current draft.

```mermaid
flowchart TD
    Start[Receive invoice] --> Supplier[Verify supplier]
    Start --> Duplicate[Check duplicate]
    Supplier --> Risk{Assess risk}
    Duplicate --> Risk
    Risk -->|clear| Guard{Payment guard}
    Risk -->|flagged| Review[Manual review]
    Guard -->|denied| Stop[Blocked]
    Guard -->|requires approval| Pause[Pause for review]
    Guard -->|allowed| Payment[Simulated payment]
    Pause -->|approved on replay and checks pass| Payment
```

## Author a graph

- Click a sequential task, then click or drag **Task**, **Condition** or **Parallel** from the library. A task inherits the former destination. A condition starts with yes and no routes. If both lead to End they share a label. A parallel step creates two branches and a join task.
- Use **Edit** to rename nodes, declare writes and effects, and change destinations. A selector must write its string key. Clear a route label to remove that route. Parallel branches return to their join and must write disjoint keys. Remove an unguarded intermediate task from its properties. For a structural rewrite, edit **Graph JSON** and choose **Validate and import**. This replaces only the draft.
- **State & settings** controls the entry node, typed fields, inputs, step limit and required stages. Set a step limit before adding a cycle. **Guardrails** lists the entire policy. Choose **+ Add** for the selected node or specify an edge as `source:destination`. Select a workflow stage and matching target. Denial can cover all targets. Approval requires a named sequential node at `node.enter`. Use at least one rule and cover every required stage. A removed condition key must be restored or explicitly changed.
- Tab to a card and press Enter to inspect it. Arrow keys move the focused card by ten units. Shift plus an arrow moves it by one. Drag the background to pan. Use **Fit** to recenter or **Auto layout** to clear manual positions. Dense graphs may need manual spacing or zoom. Escape closes a dialog.
- Undo and redo keep up to 40 edits in memory. Closing the page discards the draft. If another editor saves first, copy your draft from **Graph JSON** before loading the latest version. Reapply the changes you want to keep. Loading an older version and saving again creates a new snapshot.

## Limits and recovery

Designer simulates local execution. Test `run.recover` rules separately with a durable worker, which checks recovery between sequential nodes. A successful local replay does not verify those checks.

One store holds one history of up to 256 versions and 1,024 runs. A version supports up to 64 flat nodes and one studio policy. A run has at most 16,384 recorded decisions. The API caps requests at 512 KiB. Stricter graph, policy and [Harness](guardrail-integrations.md) limits still apply. Use a new private file when history fills. Stop the server before archiving a persistent file. Keep that archive as private as the original.

The designer provides no multi-host access, live execution, SSO or automatic deployment. A valid simulation says nothing about external system availability. Use the [qualification record](qa/graph-designer.md) for the tested environment and open checks.
