# Work on a graph across sessions

Use the unified lab for synthetic projects. Live integrations, tenant identities and production promotion are outside this local exercise. For the basic release path see [Design, review and run](studio-graph-delivery.md).

## Choose storage

By default, the launcher uses a temporary directory. To retain synthetic work across restarts, create a dedicated directory once, then reuse its absolute path. Use the [Studio prerequisites](studio-ecosystem.md#start-a-private-exercise) as an unprivileged POSIX user.

```sh
mkdir -m 700 "$HOME/maple-graph-lab"
PYTHONPATH="$PWD/apps/maple-web:$PWD/apps/maple-bot/src:$PWD" python -m tests.studio_lab --unified --graph-home "$HOME/maple-graph-lab"
```

Keep the terminal private and use each session key only on its corresponding loopback address. Keep the separate graph approval key with the reviewer. The launcher owner has all synthetic keys. Use development and staging for testing. The production environment has no release port. Protect the directory as plaintext synthetic data and keep it on a local filesystem under your control.

| What you need | Where to work |
| --- | --- |
| Edit the route and inspect saved versions | Build → Graph Designer |
| Review proposed releases and pending visits | Governance → Human Approvals |
| Submit typed inputs and reopen receipts | Execution → Workflow Runs |
| Inspect registered event timing and worker health | Quality → Observe |
| Inspect suite coverage and the digest for a proposed version | Quality → Evals |
| Change the target environment | Project selector under the Studio logo |

## Work with another reviewer

Use **Project history** to leave a note about a saved version. Feedback belongs to the selected environment. The author can recover a draft from the same project. A different tab cannot overwrite a more recent draft using an old revision. Review the newer work before continuing. Keep review notes and synthetic fixture data free of personal information and secrets.

## Move into staging

1. Save and simulate a development graph. Check its bindings, then request independent release review. Ask the reviewer to check the saved definition and simulation before approving.
2. Select the approved version, open **Project history** and choose **Send to staging**. Keep the artifact digest.
3. Select staging within the same project. Sign in again. In **Project history**, verify the digest and choose **Import for review**.
4. Run the staging checks and simulate the imported version. Approval in development grants no authority in staging. Review and approve the staging release separately before submitting a run.

## Recovery

Stop the launcher cleanly before taking a private copy of the entire project directory. Preserve owner-only modes. Rehearse recovery in a separate directory. Check saved versions, notes and simulation history before creating fresh approvals. Treat concurrent writers, damaged history and changed permissions as reasons to stop and inspect the store. Use a different empty directory for a clean exercise. Do not repurpose a production data directory.

## Bind work to a version

Start from a saved graph. A field mapping must populate the task's declared writes from available input fields of the same type. A project agent needs a matching revision and configuration fingerprint, an available text field as its topic and one text output. Its local model, retrieval and tool choices come from the agent configuration. Session memory accepts an optional text field. Avoid personal data in both fixtures and reference material.

Run up to eight synthetic cases against a version. Each case spends one project unit and supplies typed inputs and at least one expected value or text fragment. A binding on an unvisited route fails the coverage gate. A simulation remains required for release. After proposing a version, save a new version to change the tested bindings. Test-mode grants during an evaluation cannot approve registered work.

## Manage a registered worker

The reviewer uses the separate graph approval key to control a registered deployment. Disabling admission stops new requests. Pausing the worker stops processing at a transition boundary. Resume a paused worker or replace a failed process. Check receipts before taking further action. Keep existing run IDs when recovering from a lost response.

Rollback redirects admission to an earlier approved version of the same graph with a running worker. Prior runs retain their original version. Disable submission and drain outstanding work before retiring a version. An uncertain external effect requires independent evidence. Never treat a replacement worker as permission to repeat it. No actual external payment or service is connected in this lab.

## Work on a large canvas

Shift-click or use **Multi-select** to toggle nodes. Keyboard users can press Shift+Enter. Drag or use the arrow keys to move selected nodes together. Align the group or copy and paste within the open graph. Copies carry internal routes, scoped guardrails and effect declarations. Connect the pasted nodes before validating the graph. Choose **Center on** or click the overview to navigate. Under **Versions**, compare two saved graphs to inspect changes side by side.

## Debug a nested thread

Open **Threads**, inspect a saved execution, choose a node and set a breakpoint. Run stops at the next exposed matching checkpoint. Breakpoints belong to the open inspection session. On a child graph call, step into its execution or step over the call to inspect the parent. Step out to return from the child. From the execution trace, select a checkpoint and fork it to compare an alternative without overwriting the original thread. These are browser-driven synthetic threads. Registered worker processes use the separate operational controls.

![Selecting tasks on a saved invoice graph](qa/graph-advanced-canvas.png)

![Inspecting a child execution at a breakpoint](qa/graph-advanced-debugger.png)

## Check a change before promotion

For Invoice Review, save a version and open **Components**. On the risk task select fixed values and choose the flagged route. In the cases editor use this synthetic example.

```json
[
  {"inputs": {"amount": 20}, "expect": {"route": "flagged"}, "contains": {}}
]
```

Choose **Save and test**. Read the case result and coverage. A passing case can leave an alternative route unvisited. Change the expectation to a different value to confirm the proposal gate blocks a failing suite. Correct it and run the test again. Save new versions to compare alternative configurations after release review begins.

**Quality → Evals** lists proposed versions with their suite digests and covered nodes. Use **Components** to diagnose failures before proposal. **Quality → Observe** shows worker status, completed-run mean time and event offsets from submission. Refresh after a worker changes state. Elapsed time includes waiting for human decisions.

## Restart boundaries

This table describes a graph home without execution recovery. For persistent synthetic checkpoints and receipts, [start a recovery-enabled lab](graph-restart.md). Once enabled, keep using both flags with that home. A launch that would silently fall back to disposable runs is refused.

| Retained with a graph home | Recreated on launch |
| --- | --- |
| Project catalog, saved versions, reports and draft backup | Session credentials, approval key and active releases |
| Up to 64 notes and 128 recent activity entries per environment | Registered workers, PostgreSQL runs and event timings |
| Test recipes, import records and staging handoff | Live agent configurations, current test results and review authority |

After a restart, rebuild matching agent configurations, rerun saved suites and request a new release. A missing or changed agent blocks a successful recheck. Reissue the development approval and handoff if the original release is no longer active. A partially edited draft may fail validation. In **Project history**, open **Inspect or repair draft JSON**, repair references and choose **Restore draft**. This changes the working copy. Save explicitly to create a version.

The lab allows eight releases per environment, eight starts per release and 32 registered runs per environment. Worker pause applies to an entire version. Retiring a drained version permanently closes it for that launcher session. Use admission controls for a reversible stop. A worker checks for loss of its launcher before polling and again before taking a step. An already admitted transition can still finish. If the launcher crashes, inspect any remaining local database processes and pending effects before starting another exercise. The local project store has one writer and no automated replication. Take backups only after shutdown.
