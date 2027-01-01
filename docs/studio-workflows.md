# Build → Workflows

Use Workflows to put named steps in order, check the cost of walking that path and send a version to another person for review. Open [Graph Designer](studio-graph.md) for typed state, branches, forks, guardrails or registered workers. The [Studio lab](studio-ecosystem.md#start-a-private-exercise) provides the two separate sessions used below.

![Ordered steps with a cost simulation](qa/workflows-editor.png)

## Save and continue

Choose **Save draft** or press **⌘S / Ctrl+S** in the editor. Each save adds a numbered revision to the current author session, including unfinished steps and the simulation budget. After navigating elsewhere in Studio, return to Workflows, choose **Saved revisions** and select **Restore**. The editor starts with the ticket example until you restore a revision. At 128 saves the library stops accepting new revisions and keeps all existing ones.

**Download copy** keeps the current draft on your computer. Check Downloads for the `.draft.json` file before reloading the browser, switching projects or signing out. These actions end the session library. Use **Open draft** to resume from a file up to 64 KiB. It contains only the name, steps, test budget and format marker. Keep secrets out of these fields. A restored draft requires fresh validation before submission.

**Test budget limits** checks the complete path and a second run one unit below its cost. It compares the attempted steps, spend and stop reason with the expected outcome. Changing the draft clears the results.

## Rehearse an invoice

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
