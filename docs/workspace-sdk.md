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
