# Build → Workflows

For real handlers, follow the [production activation guide](production-runtime.md) before granting access. A managed listener uses the installed release catalog in Build → Workflows. A saved lab draft requires a separate reviewed graph and worker implementation.

Use Workflows to put named steps in order, check the cost of walking that path and send a version to another person for review. Open [Graph Designer](studio-graph.md) for typed state, branches, forks, guardrails or registered workers. The [Studio lab](studio-ecosystem.md#start-a-private-exercise) provides the two separate sessions used below.

![Ordered steps with a cost simulation](qa/workflows-editor.png)

## Keep a project library

The unified offline lab separates the ordered draft from its executable configuration. Open **Build → Workflows** in the author session. Choose **Save to project** to keep the name, steps and test budget under a project label. Save an unfinished path before configuring handlers. Each save adds a version. Choose **Open version** to resume one. To keep a separate copy, change the label and choose **Save as**. A stale save leaves the editor intact. Refresh the library, compare against the latest version and save under a fresh label to preserve both edits.

For persistence across local restarts, choose a new private POSIX directory. Run from the repository root with the same environment as the [Studio lab](studio-ecosystem.md#start-a-private-exercise).

```sh
mkdir -m 700 "$HOME/maple-workflow-lab"
python -m tests.studio_lab --unified --graph-home "$HOME/maple-workflow-lab"
```

On subsequent launches use the same command without the directory creation step. Keep the launcher open and protect its role keys. Use one launcher per directory. Without this flag the library lasts only for the lab process. Development and staging have separate libraries. Project storage retains definitions, versions and reversible archive status. Releases, approvals, run traces and review credentials expire on shutdown. Use only synthetic data. Project storage is unavailable on production and external installations.

Use **Duplicate** to copy a saved version into a new library entry. **Append steps** copies the selected version into the current editor. Rename overlapping steps before appending and check source and output mappings afterwards. The copy is independent. A library holds up to 32 workflows, 64 versions each and 2 MiB of definitions in total. Each session retains the most recent 32 runs and 128 activity entries per scope.

## Configure and test a release

![Typed step configuration and plan results](qa/workflow-config.png)

1. Start a two-step ticket. Set the project label to `claims` and choose **Configure steps**. Workflow, event, group and step identifiers begin with a letter and contain up to 63 letters, digits or underscores. Reserve `input` for the initial value.
2. Choose string input and output. Set `classify` to `agent-triage` with source `input`. Set `review` to `uppercase` with source `classify`. Return the output of `review`. Under **Test plan**, try `urgent invoice` and expect `URGENT`. The synthetic classifier returns `urgent` for text containing that word or numbers of at least 100, otherwise `routine`.
3. To test a condition, set the second step to run only when its source equals `urgent`. A skipped output step leaves no result and the run fails. To exercise parallelism, clear the condition, give both steps the same group name and map both to `input`. Adjacent group members run with up to four workers. The trace lists attempts in step order. Downstream steps can use results from completed groups.
4. Try `flaky` with one retry. Its first attempt fails and its second succeeds. The `slow` fixture takes 500 simulated milliseconds. Try a 100 ms timeout with zero retries. Choose stop to end after the current group or continue to let independent later steps run. A missing dependency skips the consumer. Timeouts use a synthetic clock. Other handlers pass through a value, return text length, double an integer or fail deliberately.
5. Select a trigger, retest, then save the configured version. **Test budget limits** checks the ordered path separately. Session revisions, draft files and exported definitions cover only that path. Use the project library to retain handler configuration.

## Release, operate and roll back

Request deployment for the exact saved version. In the reviewer session, open **Workflows**, refresh the library and inspect the mappings, trigger and failure settings. Enter the separate workflow review key from the launcher. Approve or reject the deployment. Approval activates that version in the scoped lab. It does not run the workflow.

![Independent deployment review](qa/workflow-release.png)

Refresh the author library. Provide a string of up to 128 printable ASCII characters or an integer from −1,000,000 to 1,000,000. Run manually, deliver a matching synthetic event or check a due interval. Schedule checks use server time and require an operator action. No background scheduler or webhook runs. The engine only offers fixed offline handlers.

Inspect **Run history** for the version, output and attempt trace. **Replay** reads the recorded evidence without executing handlers. To roll back, request deployment of an earlier saved version and have the reviewer approve it. Deactivate a release before archiving. Archived items can be restored. A changed policy requires fresh review.

```mermaid
sequenceDiagram
    participant A as Author
    participant L as Project library
    participant R as Reviewer
    participant E as Offline engine
    A->>L: Save draft and configuration
    A->>L: Request deployment of version
    R->>L: Inspect and approve version
    A->>L: Manual run, event or due tick
    L->>E: Execute pinned version
    E-->>L: Attempts and output
    L-->>A: Replay recorded trace
```

## Session drafts and ordered proposals

Choose **Save draft** or press **⌘S / Ctrl+S** in the editor. Each save adds a numbered revision to the current author session, including unfinished steps and the simulation budget. After navigating elsewhere in Studio, return to Workflows, choose **Saved revisions** and select **Restore**. The editor starts with the ticket example until you restore a revision. At 128 saves the library stops accepting new revisions and keeps all existing ones.

**Download copy** keeps the current draft on your computer. Check Downloads for the `.draft.json` file before reloading the browser, switching projects or signing out. These actions end the session library. Use **Open draft** to resume from a file up to 64 KiB. It contains only the name, steps, test budget and format marker. Keep secrets out of these fields. A restored draft requires fresh validation before submission.

**Test budget limits** checks the complete path and a second run one unit below its cost. It compares the attempted steps, spend and stop reason with the expected outcome. Changing the draft clears the results.

## Rehearse a separate ordered proposal

This queue runs the ordered path once after approval. Use project deployment above for configured handlers.

1. As author, open **Build → Workflows**. Choose **Invoice review** and **Start draft**. Rename, move or remove steps. Use **Undo** and **Redo** to revisit up to 64 edits, including template replacements.
2. Set **Cost limit in units** to 2 and choose **Simulate cost**. The first two steps are simulated. The third marks the budget stop. Increase the limit to 4 and simulate again. These are synthetic units used by the test harness. The limit applies only to simulation. It does not restrict an approved execution.
3. Use **Validate workflow** after edits. **Export JSON** keeps the linear definition on your device. Use **Download copy** instead to retain the test budget. Undo history stays in the open editor. Import an exported UTF-8 file up to 64 KiB or paste JSON. **Check definition** sends the text to the local sandbox. Inspect the comparison before choosing **Use as draft**.
4. Choose **Prepare for review**, enter a new release version such as `r1` and choose **Prepare proposal**. Check the policy and digest. **Download proposal** saves review evidence. The proposal and the reusable workflow JSON are separate files. Choose **Submit to lab** once and verify the record in **Workflow submissions**. If the response is uncertain, refresh the queue before acting.
5. In the reviewer session, open **Build → Workflows**. Refresh the queue and inspect the version, submitted definition, policy and digest. Use the separate workflow review key from the private launcher terminal to approve or reject. Approval runs the fixed synthetic handlers. Step names do not bind real services or agents.
6. The author can refresh the queue, inspect completed steps, withdraw an undecided proposal or use **Compare with draft** to start another revision. Changing a copy leaves the submitted version unchanged. Submit a new release version for a new decision.

![Comparison with the submitted version](qa/workflows-compare.png)

## Boundaries

The editor accepts one stateless path of 1–64 uniquely named steps. Its importer refuses definitions it cannot preserve. The lab queue is scoped to the selected environment and holds up to 32 proposals. The reviewer key is separate from the graph approval key. Keep both out of drafts. A stale policy requires new review. An unresolved effect requires operator investigation. Never resubmit it as a recovery action.

The unified lab discards this submission queue on shutdown. Graph recovery flags apply to registered graph runs only. Outside the lab, preparing a proposal grants no execution authority. See the [supervised pilot](studio-pilot.md) for decision receipt handling.
