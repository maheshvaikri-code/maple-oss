# Workspace browser SDK 1.0.0

This public ES module contract accompanies the [enterprise lab](workspace-enterprise.md). The gateway serves it at `/workspace-sdk.js`. There is no registry package. Serve your code from the same trusted origin as the gateway. The stock lab serves a fixed asset list and disallows framing. For a working integration see [the included application](../apps/maple-workspace/enterprise.js). Never put a bearer in a URL, persistent storage or a client bundle.

## Read a conversation

In an application module on the Workspace origin, pass the key from the sign-in form and an empty element. This example uses key mode. Keep the client alive for the session if the application has more work to do.

```js
import { VERSION, Workspace, specialistResults } from "/workspace-sdk.js";

export async function showLatest(key, target) {
  if (VERSION.split(".")[0] !== "1") throw new Error("Unsupported SDK");
  const client = new Workspace(key);
  try {
    const { items } = await client.read();
    const item = items[0];
    target.replaceChildren(item ? specialistResults(item.steps) : "No conversations yet.");
  } finally {
    client.close(false);
  }
}
```

## Exports

| Name | Contract |
|---|---|
| `VERSION` | Semantic version string. Breaking API changes require a major version increment. |
| `labels` | Frozen display labels keyed by draft, miss, pending, completed and rejected. |
| `loginMode()` | Resolves to true for OIDC, false for gateway keys. |
| `begin(account)` | Pass a configured account such as red.alice. Starts a fresh login, records tab binding in sessionStorage under workspaceLogin and redirects to the configured local provider. |
| `finish(params, pending)` | Pass URLSearchParams from the callback and the saved workspaceLogin string. Consume the storage entry and remove the query from browser history before calling. Resolves to a session key. Restart login on failure. |
| `new Workspace(key)` | One nonempty bearer string per instance. Never share across identities. |
| `client.read(path, body, signal)` | Returns a promise for validated state. Defaults to /state and an empty object. Optional AbortSignal. Only the four operations below are accepted. |
| `client.close(revoke)` | Aborts local requests and forgets the key. Pass true for an OIDC session and await revocation. False ends only local use of a reusable launcher key and returns undefined. |
| `specialistResults(steps)` | Returns a DocumentFragment with an interactive results table and token bars. Mount once per page. Pass validated item steps. |

## Operations

All four send JSON via POST. IDs use 1–64 ASCII letters, digits, underscores or hyphens. Choose unique run IDs per tenant, for example with `crypto.randomUUID()`.

| Path | Body | Retry behavior |
|---|---|---|
| /state | `{}` | Safe to read repeatedly. |
| /work | `{threadId, runId, question, document, parentRunId?}` | Author only. Provide a nonempty question up to 500 characters and a document string up to 4,096 UTF-8 bytes, empty for no attachment. Use the latest run as parent for a follow-up. An exact committed replay returns current state. Preserve the request if the outcome is uncertain. |
| /decision | `{threadId, revision, action, draft?}` | Authors submit with action submit and 1–1,500 characters of draft. Reviewers approve or reject without a draft. Read current state before retrying. Never apply a decision to a different revision silently. |
| /archive | `{threadId, revision, archived}` | Authors set a boolean on a completed conversation. Read state before retrying. |

The result contains tenant, actor, role, items, tools, activity and archiveDays. Each item carries threadId, runId, question, source, draft, status, revision, receipt, archived and steps. Each step has agent, detail, tokens and passed. Authors can see prior turns in history. Reviewers see submitted or decided items without history, active jobs or tools. A tenant holds up to 50 conversations with eight turns each.

HTTP failures reject with a Response. Handle 400 by fixing input, 403 by checking identity and role, 409 by refreshing state, 429 by checking capacity or budget and 503 by checking the local service. Malformed state and unsupported paths throw Error. Network failures and aborts propagate browser errors. Work times out after 60 seconds and other operations after 15. An aborted read cannot undo a committed operation.

## Stream a runtime turn

The unpublished 1.0.0 contract includes an optional `client.stream(body, onProgress, signal?)` method for [durable workers](workspace-runtime.md). Existing read calls still work. Runtime state adds `runtime.model` (model ID or null) and `runtime.pending` (the owning author's unfinished request or null). Only authors can submit work. Both work paths require an empty document in this profile.

```js
export async function ask(client, status, signal) {
  const state = await client.read();
  if (!state.runtime || state.role !== "author") throw new Error("Runtime author required");
  const body = state.runtime.pending ?? {
    threadId: crypto.randomUUID(), runId: crypto.randomUUID(),
    question: "Can I return an order?", document: ""
  };
  return client.stream(body, ({stage, kind, attempt}) => {
    status.textContent = [stage, kind, attempt].join(" · ");
  }, signal);
}
```

The SDK posts the same JSON as /work to /work-stream. Each UTF-8 event-stream record is one data line containing JSON followed by two LF characters. A progress frame has type progress plus revision, stage, kind and attempt. The synchronous callback receives those four fields. Revision starts at one per stream. Stage is workflow, router, researcher or evaluator. Attempt is a nonnegative integer. Events contain no question or draft. A complete frame ends the stream and the promise resolves to a fresh /state snapshot. An already committed replay can complete without callbacks.

A late error frame carries type error and status. Both late and HTTP failures reject with a Response. In addition to the errors above, 504 means refresh and resume the exact pending request after checking worker health. For 423 stop and inspect the uncertain task. The SDK rejects malformed, truncated or oversized streams (over 32,768 decoded UTF-16 code units). It never reconnects automatically. Abort stops the client wait only. After losing contact, refresh as the original author, inspect saved results and resume only the identical request.
