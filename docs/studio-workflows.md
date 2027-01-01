# Build → Workflows

Use Workflows to put named steps in order, check the cost of walking that path and send a version to another person for review. Open [Graph Designer](studio-graph.md) for typed state, branches, forks, guardrails or registered workers. The [Studio lab](studio-ecosystem.md#start-a-private-exercise) provides the two separate sessions used below.

![Ordered steps with a cost simulation](qa/workflows-editor.png)

## Rehearse an invoice

1. As author, open **Build → Workflows**. Choose **Invoice review** and **Start draft**. Rename, move or remove steps. Use **Undo** and **Redo** to revisit up to 64 edits, including template replacements.
2. Set **Cost limit in units** to 2 and choose **Simulate cost**. The first two steps are simulated. The third marks the budget stop. Increase the limit to 4 and simulate again. These are synthetic units used by the test harness. The limit applies only to simulation. It does not restrict an approved execution.
3. Use **Validate workflow** after edits. **Export JSON** keeps the linear definition on your device. The budget and editing history belong to the open editor. Drafts are lost when the session ends. Import an exported UTF-8 file up to 64 KiB or paste JSON. **Check definition** sends the text to the local sandbox. Inspect the comparison before choosing **Use as draft**.
4. Choose **Prepare for review**, enter a new release version such as `r1` and choose **Prepare proposal**. Check the policy and digest. **Download proposal** saves review evidence. The proposal and the reusable workflow JSON are separate files. Choose **Submit to lab** once and verify the record in **Workflow submissions**. If the response is uncertain, refresh the queue before acting.
5. In the reviewer session, open **Build → Workflows**. Refresh the queue and inspect the version, submitted definition, policy and digest. Use the separate workflow review key from the private launcher terminal to approve or reject. Approval runs the fixed synthetic handlers. Step names do not bind real services or agents.
6. The author can refresh the queue, inspect completed steps, withdraw an undecided proposal or use **Compare with draft** to start another revision. Changing a copy leaves the submitted version unchanged. Submit a new release version for a new decision.

![Comparison with the submitted version](qa/workflows-compare.png)

## Boundaries

The editor accepts one stateless path of 1–64 uniquely named steps. Its importer refuses definitions it cannot preserve. The lab queue is scoped to the selected environment and holds up to 32 proposals. The reviewer key is separate from the graph approval key. Keep both out of drafts. A stale policy requires new review. An unresolved effect requires operator investigation. Never resubmit it as a recovery action.

The unified lab discards this submission queue on shutdown. Graph recovery flags apply to registered graph runs only. Outside the lab, preparing a proposal grants no execution authority. See the [supervised pilot](studio-pilot.md) for decision receipt handling.
