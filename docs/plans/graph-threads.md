# Execution plan

1. Compare recorded checkpoints and show the earliest differing boundary and truncation without inferring values.
2. Subject to approval, freeze the private execution protocol, implement the runner and integrate the project-scoped Studio transport and browser.
3. Verify isolation, limits, interruption, recovery, nested execution and offline agent calls. Run design and regression checks. Record actual evidence and limits.

## Proposed execution contract pending scope approval

Keep the existing graph request and authenticated scope. Only the disposable lab can enable threads. Send commands through the same route. No changes to simulation storage or external SDKs.

| Operation | Input | Behavior |
| --- | --- | --- |
| threads | None | List recent threads, status, root graph version and committed cursor. For authors, include available project agent revisions. |
| thread | Thread ID | Inspect a pinned graph and its checkpoint metadata. Omit fixture values, agent responses and review tokens for reviewers. |
| start | Graph version, synthetic fixtures and optional node bindings | Pin graph and agent versions before starting. Validate typed projections, policy stages and depth. Reserve capacity under the project lock. |
| advance | Thread ID, expected cursor and synthetic decision | Commit the next boundary. A stale cursor cannot execute work. A browser loop consumes real committed updates until paused, blocked or complete. |
| branch | Thread ID and checkpoint number | Create an independent continuation from a stored running checkpoint. Preserve parent history and recheck guardrails. |

Persist the root and child run snapshots together. Child graphs have their own policy and a typed input and output projection. Reject recursion, missing bindings, archived agents, malformed data and excess work before dispatch. Do not retain session keys or grant tokens. An interrupted approval must be evaluated afresh after recovery. A disconnection must leave an inspectable cursor and cannot cause a retry. Reviewer sessions must not create work. Budget, history count and byte limits apply per project environment.

## Qualification scenarios

- Save Invoice Review and a parent expense graph. Bind a sequential parent task to the saved invoice version. Check child interrupts, duplicate denial, terminal return and source-version isolation.
- Bind a local agent to a compatible task. Verify actual offline handler output, revision pinning and archive refusal. No network, agent credentials or external effects.
- Disconnect after a committed step, reconnect and inspect the same cursor. Race stale cursors. Branch from a middle checkpoint and verify that the prefix is not replayed.
- Verify keyboard, zoom, contrast, mobile reflow, draft protection, pending requests and scope revocation while inspecting progress.

## Frozen local contract

Proceed within the authenticated synthetic lab per user direction to cover enterprise scenarios. Existing graph-designer route. Strict JSON. No dispatch on real installations. Each command returns the normal limits or safe error.

- {op:"threads"} returns {threads:[summary],agents:[{id,version,name}]}. Reviewer gets no agent choices. {op:"thread",id} returns detail.
- {op:"start",key,version,inputs,outputs,bindings} creates the initial boundary. key is a browser UUID for idempotence. Inputs/outputs like simulate. bindings maps a sequential task ID to {kind:"graph",version,outputs} (child fixture outputs, child inputs from matching parent fields, return same-named typed writes) or {kind:"agent",id,version,topic} (literal synthetic topic, task writes zero fields or one string). One child level per bound task. Child and parent have separate policies. Reject effectful bindings and fork branches. Child effects remain fixtures. No fixture overrides for bound nodes.
- {op:"advance",id,cursor,approve} advances one parent boundary or nested work, true only for interrupted synthetic gate. {op:"branch",id,cursor,at,key} creates a new independent thread at a recorded running checkpoint. at is the historical cursor. IDs, versions, cursor are positive integers.
- summary = {id,version,cursor,status,next,parent} parent null or parent thread id. detail = {thread:summary,events:[{cursor,status,next,step,nodes,edges,writes,calls}],bindings,state}. status running/interrupted/completed/failed. next string or null. nodes,edges,writes arrays of strings. calls array of safe display strings (child version + path, agent version + outcome). bindings in response maps task to safe string label, state current synthetic state for author only, {} for reviewer. No raw answer tokens. Progress via incremental request per committed cursor, stop on interruption, stale response or closed dialog. One project unit per new start/branch/advance, duplicates don't consume. History in private per-environment SQLite.
- Engine in tools/_studio_graph_engine.py: function step(document,config,checkpoint,approve,resolve,agent) -> (checkpoint_dict,event_dict). config={inputs,outputs,bindings}. checkpoint is prior dict or None for start. event has all event fields except cursor. resolve(version:int)->document. agent(id:str,version:int)->version config dict for active project agents. All rows dict[str,Any]. Raise DesignerError for malformed data. Engine validates config and binding contents. Storage validates command shape, role, identity, quota, version, cursor, key and bounds. Server-only checkpoint may hold extra metadata. UI owns files tools/studio/graph-{designer.js,designer.css,threads.js}, maple/designer/static/app.js. Browser tests in apps/maple-web/tests/studio-graph-threads.mjs.
