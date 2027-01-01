# Work with an execution thread

A thread is a sequence of committed checkpoints for one saved graph. Use it to follow a decision, pause before more work, resume from saved state or try a different continuation. Use synthetic inputs only. The [unified Studio lab](studio-ecosystem.md#start-a-private-exercise) owns the history. A browser can reconnect to the same running lab. Ending the disposable lab ends access to its data.

| Goal | Choose | What changes |
| --- | --- | --- |
| Check paths and inject a failure | Simulate | One report with coverage and checkpoint metadata. Fixture values are omitted. |
| Inspect the first difference | Runs → Compare runs | Compares the order, status, next task, edges and declared writes for two reports on one version. A matching prefix is inconclusive if history was truncated. |
| Reuse a design and edit its contents | Compose | Adds a prefixed copy of the saved graph to the draft. |
| Call a version without copying its nodes | Threads | Binds a saved child graph to a task for one execution. |
| Continue committed work | Threads | Loads the stored cursor. A stale browser must reload before advancing. |
| Try a continuation without changing the original | Fork checkpoint | Starts an independent history from a running checkpoint. |

## Trace an expense request

1. In **Build → Graph Designer**, save the Invoice Review example. Leave the amount high enough to trigger its approval rule.
2. Create an expense_request graph using the guarded task template and save it. Both graphs have an integer amount input.
3. Open **Threads**. Bind the start task to the saved Invoice Review version. The child receives matching typed fields and returns only the parent task's declared outputs. A child can run its own checks even when there are no outputs to return.
4. Start the thread. Advance once or run through the next interruption. Inspect the child path and the current checkpoint. A synthetic approval applies only to the pending gate. The parent review remains independent.
5. Reopen the thread from another signed-in window. The author can continue or branch. The reviewer can inspect progress without granting an approval or seeing synthetic state values.

![A child workflow paused at Issue Payment](qa/graph-threads.png)

Choose **View child graph** to see the path to the payment gate. Choose **View parent graph** to see the caller. The checkpoint number advances for each committed boundary. Step counts refer to the parent, so they can hold steady while the child is running. Choose **Approve and resume** to continue past the synthetic gate, then **Run** to reach the parent review. To fork, select a running checkpoint and choose **Fork checkpoint**. The first event identifies its source. The original inputs, bindings and policy stay pinned.

## Bind a project agent

Create an agent in **Build → Agents** in the same project environment. In Threads, choose an eligible task and an agent revision. Supply a short synthetic topic. Use one string write to capture the agent answer, or no writes to check execution alone. The lab calls the local managed-agent runtime with simulated models and offline tools. There is no provider credential, persistent chat session or deployment behind that call.

## Failure and recovery

- A closed browser stops requesting more steps. An already admitted request may finish. Inspect the newest cursor before continuing.
- If another operator advanced first, reload the thread and check the new task before issuing a fresh command. Repeating an old cursor cannot run that task again.
- A project pause or exhausted budget prevents additional execution. Reading history stays available to authorized roles.
- A branch does not change its parent or erase a denial. Policy is evaluated during execution. No thread action grants a workflow release, deployment or external effect.

## Limits and API

- A binding can call one saved child level. It must attach to a sequential task without an effect. Every route reaching the call must supply its inputs and every child exit must supply the declared returns. Child tasks use synthetic fixtures. Deeper calls, arbitrary Python handlers and edits to saved checkpoint bytes are unavailable.
- One committed start, advance or fork uses one shared project unit. The separate graph-threads.sqlite file caps each environment at 256 threads, 512 checkpoints per thread and 4,096 checkpoints overall. It budgets 64 MiB of serialized payload with 1 MiB reserved for the next boundary. This excludes SQLite overhead. History is private to the lab and has no automatic eviction.
- On the authenticated scoped POST route `/api/graph-designer`, `{"op":"threads"}` lists threads and `{"op":"thread","id":1}` inspects one. Author commands are start, advance and branch. Start and branch take a UUID key. Reuse the same key only for the identical command. Advances must match the current cursor. See the [request fields](plans/graph-threads.md#frozen-local-contract) and [executable checks](../tests/test_studio_graph_threads.py).
- Agent versions are pinned to their content. Archiving a bound agent prevents further work. After reconstructing a lab object the project fleet and meter are in memory. The identical active definition must be present to resume an agent binding. This is not a production restart guarantee.

## Storage and control flow

```mermaid
sequenceDiagram
  participant A as Author
  participant S as Scoped Studio lab
  participant D as Project SQLite
  participant E as Guarded workflow
  participant R as Reviewer
  A->>S: Start with saved version and typed fixtures
  S->>D: Save initial checkpoint
  loop While running and connected
    A->>S: Advance expected cursor
    S->>D: Check current cursor
    S->>E: Restore and execute to a boundary
    E-->>S: Checkpoint and event
    S->>D: Commit before replying
    S-->>A: Updated cursor and progress
  end
  R->>S: Inspect recorded progress
  S-->>R: Metadata without state values
```

This is browser-driven incremental execution. There is no unattended worker or server-push subscription. Cross-host recovery, production workloads and real approvals remain separate from this lab.
