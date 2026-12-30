# MAPLE Workspace · support replies

Use this private preview to try both sides of a support review on one computer. Workspace serves the people writing and reviewing a reply. [Management Studio](../README.md#management-studio) serves operators. The two applications have separate access controls and data.

This guide covers the single-gateway preview. For shared conversations, separate tenant keys and a read-only Studio report, follow the [PostgreSQL team lab](workspace-team.md).

For searchable conversations, attachments, local OIDC, a specialist workflow and Studio budgets, use the [enterprise lab](workspace-enterprise.md).

## Try a review

From the source checkout with [Core installed](../README.md#installation) and Python 3.10 or later, start the launcher in a private terminal.

```sh
python -m tools.workspace
```

1. Keep the terminal open. Open the printed loopback URL in two separate browser profiles. Use current Chrome. Paste only the **author** key in the first profile and only the **reviewer** key in the second.
2. As the author, ask **How do I reset my password?** MAPLE searches three sample articles using its lexical retriever. Check the **Sign-in recovery** citation. No model or provider key is needed.
3. Edit the reply and choose **Submit for review**. Untouched or edited drafts stay out of the reviewer queue until submission. Unsubmitted edits exist only in that tab. If another tab submits first, copy any text you need from **Your unsent edits**. Distinct conflicting edits remain available in that tab until reload or sign-out.
4. As reviewer, select **Refresh**, read the exact revision and choose **Reject**. Back in the author profile, refresh, revise and submit again.
5. Refresh as reviewer. Check the new revision and choose **Approve**. Refresh as author to compare the local receipt. **Completed** means one synthetic decision was recorded. No customer received a message.
6. Try **New** with a question about Neptune. A miss cannot be submitted. Sign out in both profiles. Press Enter in the launcher to discard the entire workspace and invalidate both keys.

![Reviewer checking revision four of a sign-in reply before deciding](qa/workspace.png)

The citation identifies the original lookup. An author can change the wording or meaning. The reviewer must check the edited text. Topic matching alone cannot establish factual accuracy.

```mermaid
sequenceDiagram
    participant A as Author
    participant W as Workspace
    participant M as MAPLE retrieval
    participant R as Reviewer
    A->>W: Ask one question
    W->>M: Search sample handbook
    M-->>W: Answer and source or miss
    W-->>A: Stream assistant text
    A->>W: Read draft and citation
    A->>W: Submit revision 1 with edits
    R->>W: Refresh queue
    W-->>R: Pending revision 2
    R->>W: Approve revision 2
    W-->>R: Completed revision 3 and receipt
    A->>W: Refresh after interruption
    W-->>A: Same receipt
```

## Resume after restart

Use a new, private directory on a trusted local POSIX filesystem. For example, run this once from your checkout with Core installed.

```sh
mkdir -m 700 "$HOME/maple-support-lab" &&
python -m tools.workspace --store "$HOME/maple-support-lab"
```

1. Ask **How can I track my order?** Then use **Follow-up question** to ask **Can I return it?** Each question searches the current wording independently. The author can read previous answers and citations. Only the latest reply can go to review.
2. Submit that reply. Sign out and press Enter in the launcher. Run just the second command again with the same directory. Open the newly printed URL and use the **new reviewer key**. Confirm the pending wording and revision before approving.
3. Sign out and restart once more. Compare the completed receipt with the one you saw before shutdown. An old key cannot open the new session.

![Author reviewing a returns answer and the earlier tracking question in a persistent workspace](qa/workspace47.png)

The store contains plaintext synthetic content. It holds up to 50 threads with eight questions each. Keep it outside the repository, cloud sync and shared folders. Use one launcher at a time. The operator owns retention and cleanup. The store preserves the latest review state and receipt. It does not provide a historical audit trail of every submitted wording. No automatic expiry or migration is provided. Never use real customer information.

The launcher checks private permissions and locks the directory. It writes a private staging file, flushes it, atomically replaces `workspace.json` and syncs the directory before acknowledging a change. The checksum detects accidental changes. Anyone controlling the OS account can still alter data. A crash before acknowledgment requires a fresh read. Opening a corrupt or busy store fails instead of silently creating a new session in memory. Preserve the directory for investigation if it fails to open.

| What survives | With a store | Default |
| --- | --- | --- |
| Questions, retrieved replies and citations | Yes | No |
| Latest submitted text, revision, status and approval receipt | Yes | No |
| Unsubmitted browser edits, keys and session metrics | No | No |

## Private interaction contract

One launcher owns a collection of up to 50 threads including misses. Only use synthetic data. Anyone with terminal access can see **both** keys. Roles exercise authorization checks without establishing two independent human identities. Never expose the port through a proxy, forward keys, save terminal output or use real credentials. Sign-out clears the page. The keys remain usable until shutdown.

Use the exact printed host and port. POST UTF-8 JSON objects with one Content-Length up to 16,384 bytes, Content-Type application/json and Authorization Bearer followed by the role key. Browser calls must be same-origin. The listener accepts up to 16 concurrent connections with a five-second socket timeout. The browser limits each request to 15 seconds.

| Request | Who | Result |
| --- | --- | --- |
| POST `/agent` with the example below | Author | HTTP SSE assistant text. The same thread, run and trimmed question replay the original answer. Changing the question or reusing only one identifier conflicts. |
| POST `/turn` with the same input | Author | Stream one lookup and reply. To continue a draft or miss, reuse the thread ID, choose a new run ID and add `"parentRunId":"r1"` for the current run. |
| POST `/metrics` with `{}` | Both | Aggregate MAPLE Observe counts for this launcher. |
| GET `/mode` | Local browser | Public boolean `persistent` inside a JSON object. No path or content. |
| POST `/state` with `{}` | Both | JSON object with `role` and `items`, newest thread first. Reviewers see pending, rejected and completed items. Reads have no side effects. |
| POST `/decision` with `{"threadId":"t1","revision":1,"action":"submit","draft":"Select Forgot password."}` | Author | Submit a draft or rejected reply of 1–1,500 trimmed characters. Returns the updated snapshot. |
| POST `/decision` with `{"threadId":"t1","revision":2,"action":"approve"}` | Reviewer | Approve a pending revision once, or use `reject` to return it. Returns the updated snapshot. Decisions advance the revision. Stale retries conflict. |

```json
{
  "protocolVersion": "1.0",
  "threadId": "t1",
  "runId": "r1",
  "messages": [{"id":"m1","role":"user","content":"How do I reset my password?"}],
  "state": {}, "context": [], "tools": [], "forwardedProps": {}
}
```

Use fresh identifiers of 1–64 ASCII letters, digits, underscores or hyphens. Supply one user message of 1–500 trimmed characters. The four empty options and version can be omitted. The [AG-UI HTTP SSE](https://docs.ag-ui.com/spec/1.0/basic/transports/http-sse) preview emits `RUN_STARTED`, `TEXT_MESSAGE_START`, one or more `TEXT_MESSAGE_CONTENT` deltas, `TEXT_MESSAGE_END` and `RUN_FINISHED`. Run completion ends the answer. Review happens separately through private host controls. The browser uses `/turn`, which adds `TOOL_CALL_START`, `TOOL_CALL_ARGS`, `TOOL_CALL_END` and `TOOL_CALL_RESULT` before assistant text. The fixed `handbook_search` tool reports an empty argument object and a source label. A `STATE_SNAPSHOT` before completion carries threadId, runId, revision, status and source for that run. Exact replays return the original snapshot. Use `/state` for the latest review and author history. Send only one new user message per request, with empty client state. No arbitrary tools, transcript uploads, state patches or protocol-wide conformance are implied.

The snapshot includes threadId, runId, question, draft, source, revision, status and receipt. The receipt is empty until approval. See [the continuation contract](plans/workspace47.md), [storage decision](adr/260-workspace-durability.md) and [executable HTTP examples](../tests/test_workspace_http.py).

## Handling interruptions

| Outcome | What to do |
| --- | --- |
| 400 invalid | Check JSON, size, fields and text. |
| 403 denied | Check the exact URL and role key. |
| 409 conflict | Refresh and inspect the current revision. |
| 429 capacity | Start a new thread at eight turns. At 50 threads, choose a fresh lab directory or finish the session. |
| 503 unavailable | Stop writing and inspect the store and permissions. Reopen and confirm state before further decisions. |
| Lost connection or partial stream | Read state before deciding whether anything remains to do. The UI attempts a read after interrupted work and blocks writes if that fails. Never replay an approval blindly. |
| Launcher exited | Keys expire. Only a selected persistent store retains server state. An open tab may still show its last snapshot and unsent edits. Sign out or reload to clear it. For a separate PostgreSQL recovery exercise see [distributed execution](../README.md#distributed-execution). |

### Continue with an AG-UI client

An initial request to `/turn` uses the example above. For the next turn, send a new input like this on the same thread.

```json
{
  "protocolVersion": "1.0",
  "threadId": "t1",
  "runId": "r2",
  "parentRunId": "r1",
  "messages": [{"id":"m2","role":"user","content":"How do I track it?"}],
  "state": {}, "context": [], "tools": [], "forwardedProps": {}
}
```

In the TypeScript client, use `HttpAgent.run(input)` to send a continuation with the explicit parent and only the new message. A client replaying its entire message history or sending the previous state snapshot as input will receive 400. After this second lookup, the author must submit revision 2 and the reviewer must decide revision 3. A rejected reply remains editable. Start a new thread for a different question after review begins.

```mermaid
sequenceDiagram
    participant A as Author
    participant W as Workspace
    participant D as Private store
    participant R as Reviewer
    A->>W: Continue thread from run r1
    W->>D: Commit answer r2 and prior history
    W-->>A: Tool result, answer and snapshot at revision 2
    A->>W: Submit exact reply at revision 2
    W->>D: Sync pending revision 3
    Note over W,D: Restart with the same directory and fresh keys
    D-->>W: Recover pending revision 3
    R->>W: Approve revision 3
    W->>D: Sync completed revision 4 and receipt
    R->>W: Refresh after lost acknowledgment
    W-->>R: Same receipt
```

## Session metrics

Both roles can view aggregate counts. MAPLE Observe counts attempts to use the answer and decision endpoints, including retries and failed requests. Lookups count actual handbook searches. An unmatched question is a miss. State reads, polling and static assets do not inflate the counts. No prompts, answers, bearer keys or client identifiers enter telemetry. Metrics reset at startup.

## Verification and removal

Run `python -m pytest -o addopts= -q tests/test_workspace_*.py` from the checkout. For Chrome coverage run `node apps/maple-web/tests/workspace.mjs` after installing [Web development dependencies](../apps/maple-web/README.md). The application checks run both commands. To retire the preview, close both profiles and stop the launcher. No database migration, installed service or SDK change is involved.
