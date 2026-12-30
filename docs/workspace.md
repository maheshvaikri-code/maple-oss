# MAPLE Workspace · support replies

Use this private preview to try both sides of a support review on one computer. Workspace serves the people writing and reviewing a reply. [Management Studio](../README.md#management-studio) serves operators. The two applications have separate access controls and data.

## Try a review

From the source checkout with [Core installed](../README.md#installation) and Python 3.10 or later, start the launcher in a private terminal.

```sh
python -m tools.workspace
```

1. Keep the terminal open. Open the printed loopback URL in two separate browser profiles. Use current Chrome. Paste only the **author** key in the first profile and only the **reviewer** key in the second.
2. As the author, ask **How do I reset my password?** MAPLE searches three sample articles using its lexical retriever. Check the **Sign-in recovery** citation. No model or provider key is needed.
3. Edit the reply and choose **Submit for review**. Untouched or edited drafts stay out of the reviewer queue until submission. Unsubmitted edits exist only in that tab. If another tab submits first, copy any text you need from **Your last unsent edit**. Only the most recent conflicting edit per question survives in that tab until reload or sign-out.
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

## Private interaction contract

One launcher owns one in-memory collection of up to 50 questions including misses. Only use synthetic data. Anyone with terminal access can see **both** keys. Roles exercise authorization checks without establishing two independent human identities. Never expose the port through a proxy, forward keys, save terminal output or use real credentials. Sign-out clears the page. The keys remain usable until shutdown.

Use the exact printed host and port. POST UTF-8 JSON objects with one Content-Length up to 16,384 bytes, Content-Type application/json and Authorization Bearer followed by the role key. Browser calls must be same-origin. The listener accepts up to 16 concurrent connections with a five-second socket timeout. The browser limits each request to 15 seconds.

| Request | Who | Result |
| --- | --- | --- |
| POST `/agent` with the example below | Author | HTTP SSE assistant text. The same thread, run and trimmed question replay the original answer. Changing the question or reusing only one identifier conflicts. |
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

Use fresh identifiers of 1–64 ASCII letters, digits, underscores or hyphens. Supply one user message of 1–500 trimmed characters. The four empty options and version can be omitted. The [AG-UI HTTP SSE](https://docs.ag-ui.com/spec/1.0/basic/transports/http-sse) preview emits `RUN_STARTED`, `TEXT_MESSAGE_START`, one or more `TEXT_MESSAGE_CONTENT` deltas, `TEXT_MESSAGE_END` and `RUN_FINISHED`. Run completion ends the answer. Review happens separately through private host controls. No multi-turn history, tools, arbitrary state, interrupts or full protocol conformance are claimed.

The snapshot includes threadId, runId, question, draft, source, revision, status and receipt. The receipt is empty until approval. See [the frozen contract](plans/workspace.md), [decision record](adr/259-workspace.md) and [executable HTTP examples](../tests/test_workspace_http.py).

## Handling interruptions

| Outcome | What to do |
| --- | --- |
| 400 invalid | Check JSON, size, fields and text. |
| 403 denied | Check the exact URL and role key. |
| 409 conflict | Refresh and inspect the current revision. |
| 429 capacity | Finish reviewing existing replies. Restart only when ready to lose all data. |
| Lost connection or partial stream | Read state before deciding whether anything remains to do. The UI attempts a read after interrupted work and blocks writes if that fails. Never replay an approval blindly. |
| Launcher exited | Server state and keys are gone. An open tab may still show its last snapshot and unsent edits. Sign out or reload to clear it. For a separate PostgreSQL recovery exercise see [distributed execution](../README.md#distributed-execution). |

## Verification and removal

Run `python -m pytest -o addopts= -q tests/test_workspace_*.py` from the checkout. For Chrome coverage run `node apps/maple-web/tests/workspace.mjs` after installing [Web development dependencies](../apps/maple-web/README.md). The application checks run both commands. To retire the preview, close both profiles and stop the launcher. No database migration, installed service or SDK change is involved.
