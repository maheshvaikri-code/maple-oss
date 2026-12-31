# Build → Agents · Shared draft and registry

For independent versions, deployment slots and reviewer controls, use [Managed agents](studio-managed-agents.md).

An author can prepare one shared lab agent and verify a staged copy. An operator can see which runtime registrations have current leases and which tasks they have handled. These are separate records. An active lease does not establish that an agent is busy or ready for release.

[Draft](qa/studio-build-agents-light.png) · [Staged copy](qa/studio-build-agents-dark.png) · [Verification](qa/studio-build-agents.md)

## Stage a synthetic agent

1. Start the [unified lab](studio-ecosystem.md#start-a-private-exercise) as Author. Open **Build → Agents**. The initial draft is Scout. Saving changes affects everyone using this lab. Use synthetic text only.
2. Choose **Edit draft**. Try `Desk`, researcher, concise and enabled knowledge lookup. Save. These controls select a pattern and simulated response style. They do not connect a model provider.
3. Enter `access` and choose **Run test**. Check the answer, citation, tool trace and synthetic tokens. **Evaluate run** checks the most recent run for lookup and cited evidence. Editing the next topic does not change the run being evaluated.
4. Choose **Review staging**. Compare the current slot with the candidate name, revision, configuration and prompt. Cancel to leave the slot unchanged or **Confirm staging** to run a fresh access check and replace the offline slot. Documents and session memory stay behind.
5. **Test staged agent** runs the fixed access check again. Compare the draft with the staged copy after an edit. **Revert staging** previews the single rollback target. Confirm to restore it, or clear the slot if the target is empty. Reverting keeps the draft.

To see a failure, disable lookup, save, run and evaluate. Restore lookup and repeat the test to qualify again. Only a passing evaluation immediately preceding staging qualifies. Another successful workspace command can invalidate that sequence. If a reply is lost, reload the draft and inspect the slot before taking further action. Reloading discards unsaved edits. The lab has no persistent version library or production rollout process.

## Inspect registrations

Search by ID or advertised capability and filter by lease. Each row counts distinct sampled runs with an assigned task for that ID. **Inspect agent** lists the agent's tasks and **Assigned runs** opens the matching run history. The first 100 registrations and up to 50 recent runs bound the sample. Reviewers and hosts without the writable lab retain inspection.

## Wiring

| Control | Source | Effect |
| --- | --- | --- |
| Registry and task details | Authenticated Studio snapshot | Local search and filter, no registration writes |
| Shared draft | POST /api/ecosystem with an empty object, then configure | Scoped agent configuration and selected prompt |
| Test and evaluate | run, evaluate | Offline response, trace, tokens and citation check |
| Stage and verify | deploy, smoke | Server checks revision, feature, work limits and fixture |
| Restore | revert | Restore one prior slot or empty the current one |

[Command fields and limits](studio-ecosystem.md#operate-from-a-terminal) · [All workspace pages](studio-actions.md)
