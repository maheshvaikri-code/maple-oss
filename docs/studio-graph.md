# Build → Graph Designer

Use the [unified Studio lab](studio-ecosystem.md#start-a-private-exercise) to model a process with synthetic inputs. Select the [project and environment](studio-projects.md) under the logo. Authors design and simulate. Reviewers can read saved versions, compare changes and inspect recorded runs. The [standalone editor](graph-designer.md) has its own history.

![Invoice Review with parallel supplier checks, a conditional route and payment guardrails](qa/studio-graph.png)

To deliver a saved design, follow the [project release and execution walkthrough](studio-graph-delivery.md).

For incremental execution, local agent bindings and recovery from a committed checkpoint, see [Execution threads](graph-threads.md).

## Follow an invoice through two paths

1. Open **Build → Graph Designer** as author in a fresh lab. Select **Issue Payment**. Inspect the approval and duplicate rules in the right panel. Choose **State & settings** to review field types.
2. Choose **Validate** and **Save version**. Saving checks the graph and policy together. The project environment has one ordered history for all named graphs. If another author has advanced it, review the newer version before saving again.
3. Choose **Simulate → Run simulation** with the example values. The large invoice pauses before payment. Under **View path coverage**, use **Next checkpoint** to see the committed edges, declared writes and next node. Zoom or fit the diagram. Select a node to read its incident paths.
4. Close the report. Run a second simulation with **Grant synthetic approvals** selected. Use **Compare runs** to find the first differing checkpoint and compare coverage on the same version. Try the flagged route, a duplicate or a node failure. Synthetic approvals only affect the current simulation. They cannot authorize a release or pay an invoice.
5. Open **Runs** as reviewer. Inspect the exact version behind the first report even after new edits. Authors can **Edit a copy** from a report. Each simulation begins at entry.

![Recorded paths and checkpoints for the interrupted run](qa/studio-graph-coverage.png)

Solid paths committed. Dashed paths indicate attempted or untested work. The text below the map separates those cases. Counts group edges with identical endpoints. Simulation checkpoint inspection uses saved metadata only, limited to 256 entries or 64 KiB with a partial-history indicator. It cannot restore an executing thread or recover fixture values.

## Compose a second process

Choose **New graph**, name it expense_request and select the start task. Choose **Compose**, pick Invoice Review v1 and bind its amount to the integer amount field. Review the prefix, return destination, step limit, rules and effects. Choose **Insert component**. Validate, save and simulate the expanded graph. Under **Versions**, compare revisions.

- Insert after a sequential task. Inputs can bind to same-type graph inputs or writes of that task. Child exits return to the original successor. The compiler checks the combined graph before insertion.
- Insertion copies a pinned version. Its internal fields, nodes and rules receive a prefix. Later source changes have no automatic effect. Undo reverses the insertion. Reject conflicting names, writes to child inputs, unsafe rule remapping and combinations exceeding 64 nodes.
- Add tasks, conditions and parallel paths from the library. Drag nodes to arrange them. Tab to a node, use Enter to inspect and arrow keys to move. Choose **Connect to…** and select a destination or press Escape to cancel. **Auto layout** arranges the graph again.

## Operational boundaries

Use **Save version** before switching projects or closing the page. In the unified lab, wait for the draft backup confirmation before relying on **Project history** for recovery. Other editors keep drafts on the page. Each environment holds up to 256 versions and 1,024 reports. Storage is temporary by default. See [persistent synthetic projects](graph-advanced.md) for the local option. An admitted simulation costs one shared unit even if it subsequently fails. After an uncertain response check **Versions** for a save or **Runs** for a simulation before resubmitting. Reloading clears client-side warnings. There is no automatic retry.

Studio sends authenticated POST requests to `/api/graph-designer` with the current project scope. Read operations are list, get, diff and run (fetch a report). Only authors may validate, save or simulate. The [thread operations](graph-threads.md) use the same scoped route. External tools, production deployment and workflow approval are outside this lab. Existing workflow proposals remain separate. See [ADR 278](adr/278-studio-graph.md) and [verification](qa/studio-graph.md).

## Registered execution

[Run a reviewed graph independently](registered-graphs.md) using an explicit PostgreSQL installation, supervisor and registered handler version. Use a dedicated fixed-workspace Studio listener for submission and progress. Project-specific design sessions and simulation approvals remain separate.
