# MAPLE Web

[Web Network V2 in Studio](NETWORK-LAB.md) adds a private workflow designer, browser checkpoints, peer handoff and independent review. It simulates partner domains and background work on one machine.

[Studio Agent Harness](../../docs/agent-harness.md#run-studio) lets two local users step through a synthetic agent team and review the result with a private SQLite journal.

[MAPLE home](../../README.md) · [Start](#start) · [Observe](#inspect-browser-runs-with-maple-observe) · [SDK](#embed-the-sdk) · [Changes](#changes-in-this-checkout)

Compare supplier offers in your browser. Three workers independently
check price, delivery and the approval flag you supply. The page recommends
the cheapest qualifying offer. Ties go to earlier delivery, then input
order. **No mode can place an order.**

**Need a human review across tabs?** [Start Web Fleet in Studio](FLEET.md).
Queue a synthetic workflow, approve its exact checkpoint, branch the run
and inspect worker progress. This separate lab uses private PostgreSQL.
The browser-only comparison below requires no sign-in or database.

## Start

Use Node.js 22+, npm and a browser with module workers. The
[private Web package](package.json) runs from this checkout. From the
repository root, check the server syntax and inspect the package before
installing anything.

```sh
cd apps/maple-web
node --check serve.mjs
node -p 'const p = require("./package.json"); [p.name,p.version,p.engines.node,p.scripts.start].join(" ")'
```

The syntax check should exit silently. The second command prints
`@maple/web 0.2.0-dev.0 >=22 npm run build && node serve.mjs`.
This checks the launch configuration only.

In the same directory, install the locked development tools and start
the demo. Installation may need registry access. The comparison itself
needs no model, extension, account or Python service.

```sh
npm ci --ignore-scripts
npm start
```

Open the [comparison page](http://127.0.0.1:4173/). Leave the three
sample offers unchanged. After each edit select **Run comparison**.

| Budget (USD) | Max delivery | Expected result | Why |
|---|---|---|---|
| 5000 | 7 days | **Northstar Supply** at $4,250 on page load | Apex takes nine days. Harbor exceeds budget and lacks approval. |
| 5000 | 12 days | **Apex Industrial** at $3,950 | Both approved suppliers qualify. Apex costs less. |
| 3800 | 12 days | **No match** | Every offer exceeds budget. |

Open **MAPLE Observe** and select the last run. A `miss` with a passing
evaluation means the workers correctly rejected all three offers. A
failed or cancelled run has no recommendation. Run again to retry all
three checks.

For a second example, open the [workflow desk](http://127.0.0.1:4173/desk).
Compute a sum and bounds in parallel or classify “I was charged twice”
with WebAssembly. Expect `billing`. The desk takes no action on the ticket.
Stop the local server with Ctrl+C when finished.

## Choose a workspace

| Choose a workflow | What crosses the browser boundary |
|---|---|
| [Offline comparison](#embed-the-sdk) or [desk](PLATFORM.md#run-agents-in-your-application) | Workers run trusted local modules. The [synthetic ticket model](PLATFORM.md#browser-native-inference) can try WebGPU then WebAssembly locally. It can abstain. There is no cloud fallback. |
| [Connected pilot](CONNECTED.md) | A single operator pairs for 15 minutes. Python Bot searches approved files. Optional Qwen receives just the question. A separate action can submit a durable comparison. The pilot has no tenant isolation. |
| [Scoped portal](PLATFORM.md#pair-and-synchronize) | A submitter explicitly syncs summaries or comparisons without supplier names. Readers can check their own receipts. Only fixed Core workflows execute on the server. Use separate logins and profiles, private loopback gateways and synthetic inputs. |

The **MAPLE Bot** button on the comparison page uses local rules to
explain limits, approval, privacy and checkpoints. To search files,
follow the [Python Bot pairing guide](CONNECTED.md#pair-python-bot).
That gateway runs separately from the demo.

## Architecture

The [static server](serve.mjs) serves pages and modules on loopback.
The comparison and desk run in your browser. Each optional gateway serves
its own page on a different origin. Starting the demo never starts a gateway.

```mermaid
flowchart TD
    Demo["Offline demo on 4173"] --> Compare["Comparison and rule guide"]
    Demo --> Desk["Workflow desk"]
    Compare --> Checks["Cost, delivery and policy workers"]
    Desk --> Agents["Summary or inference workers"]
    Compare --> History["Page-local Observe"]
    Desk --> History
    Pilot["Paired pilot on 4174"] --> Bot["Python Bot or optional local Qwen"]
    Pilot -->|Optional comparison| Core["PostgreSQL and Core workers"]
    Portal["Scoped portal on 4175"] --> Queue["IndexedDB outbox"]
    Queue -->|Manual sync via gateway| Core
```

## Comparison workflow

```mermaid
flowchart TD
    Start["Validate input snapshot"] --> Cost["Within budget?"]
    Start --> Days["Meets deadline?"]
    Start --> Policy["Approved?"]
    Cost --> Filter["Keep offers passing all three"]
    Days --> Filter
    Policy --> Filter
    Filter --> Any{"Eligible offers?"}
    Any -->|No| Miss["No match"]
    Any -->|Yes| Rank["Sort by price, days, input order"]
    Rank --> Winner["Recommend first offer"]
```

### Local run sequence

[The page](src/app.ts) observes each attempt. The [runtime](src/runtime.ts)
validates replies and terminates all workers when the attempt ends.
An incomplete run cannot produce a recommendation.

```mermaid
sequenceDiagram
    participant Page
    participant Runtime
    participant Workers as Three workers
    participant Observe as Local Observe
    Page->>Runtime: Compare a snapshot
    Runtime->>Workers: Dispatch one task per role
    Workers-->>Runtime: Return independent verdicts
    alt All replies validated before deadline
        Runtime-->>Page: Checks and winner index or null
        Page->>Observe: Evaluate and record with run ID
    else Error, timeout or cancellation
        Runtime-->>Page: Reject comparison
        Page->>Observe: Record failed or cancelled attempt
    end
```

## Inspect browser runs with MAPLE Observe

Expand **MAPLE Observe** below the results on the [comparison page](http://127.0.0.1:4173/) or [workflow desk](http://127.0.0.1:4173/desk). Select a row to see its full trace ID, start time, elapsed time, status, evaluation and agent checks. Each page tracks its own latest 50 completed attempts, newest first. The comparison page runs its example automatically.

| Workflow | What the checks mean |
|---|---|
| Comparison | Recompute budget, deadline and approval decisions and independently rank eligible offers. A correct no-match earns a pass with status `miss`. Wrong agent results or a wrong winner earn `mismatch`. Timings include worker startup and messaging. |
| Numeric summary | Recompute sum and range against the input. Sum and bounds have separate grades. |
| Ticket classification | Show which engine ran. `review` means the classifier abstained. Predictions are unscored because the page has no ground truth. |

A dash means per-agent timing is unavailable. P50 and P95 use the nearest rank across all retained attempts, including failures, timeouts and cancellations. They measure elapsed time from local dispatch through evaluation. Parallel worker durations overlap. The failure count includes timeouts. Cancelled attempts count separately. Only scored workflows count as evaluated. Traces exclude form edits and rejected comparison or numeric inputs before dispatch, remote jobs and chat. These local workers report no LLM token usage.

**Download JSON** saves an unsigned snapshot of the visible history and window metrics. The file contains operational metadata including trace IDs, time, outcomes and checks. It omits supplier details, input values, ticket text, prediction labels, raw errors and credentials. **Export metrics** on the comparison page still produces four Core Observe v1 events for the current comparison. Match their `trace_id` to the local run ID. The history snapshot is a separate diagnostic format.

**Clear history** also excludes attempts already in flight. Leaving or reloading the page clears the window. Downloads remain on your device. Observe adds no background transmission, durable audit store or browser permissions. Run `npm run observe` with local Chrome installed to verify the dashboard. See [qualification](../../docs/qa/web-observe.md).

## Storage and export

| Action | What survives a reload |
|---|---|
| **Save** | One IndexedDB checkpoint containing your inputs. Saving replaces the previous checkpoint. **Restore** validates and loads those fields. Run the comparison again for fresh results. **Clear saved** removes the checkpoint. |
| **Download JSON** | A file on disk with the page history and metrics. Reloading starts a fresh history window and the default example. |
| **Export metrics** | A file on disk containing the current workflow and three agent events. Each uses the same trace ID. Successful agents report `ok` even when every offer fails. A workflow without a winner reports `miss`. |
| Close the page | Local workers stop. A job already submitted to Core can continue. See the [durable job sequence](#durable-job-sequence). |

Keep the origin private and use synthetic data. Same-origin code can
read IndexedDB. Browser settings or eviction can remove checkpoints.
Clear saved data before sharing a profile. Both downloads are unsigned.
Use [signed collection](ENTERPRISE.md) for remote producer reports.

## Review offers in Chromium

Keep the offline demo running. In a second terminal under `apps/maple-web`, run `npm run extension`. In a disposable Chromium profile, enable developer mode at `chrome://extensions`, choose **Load unpacked**, and select `apps/maple-web/dist/extension`. On the exact [demo page](http://127.0.0.1:4173/), complete a comparison. Click the extension icon and then **Read demo offers**. The popup lists supplier names, prices, lead times and reported approval flags by price. Check budget and deadline eligibility on the page itself.

### Change the limits once

In the same popup, enter both a budget ($0.01–$1,000,000, without commas) and a delivery limit (1–365 whole days). Try `4500.25` and `12` with the initial offers. Select **Preview changes**. Check the old and new limits and predicted supplier (Apex Industrial). Choose **Cancel** or **Apply & rerun** within 30 seconds. Editing the proposal or closing the popup invalidates a pending confirmation. A changed comparison needs a fresh preview.

Only the two limits can change. The page reruns the three workers once. **Verified** means a new run matched the prediction, including a possible no-match result. If the result is unknown or the popup closes after confirmation, inspect the page before doing anything else. The extension never retries automatically.

The popup shows a temporary receipt with a random action ID, UTC time, outcome and SHA-256 checksum over those fields. It omits offers, limits and browser identifiers. The checksum provides no proof of identity. Closing the popup discards the receipt.

Use a dedicated disposable profile and a trusted offline demo. The extension uses only `activeTab` and `scripting`. It checks the top frame, document, completed comparison and current fields. Other URLs, fragments and the connected gateway are excluded. It has no host permissions, background process, storage or external requests. Remove the development extension after use. To run the automated checks with Playwright Chromium installed and the demo running, use `npm run actions`. See the [qualification record](../../docs/qa/web-actions.md).

## Embed the SDK

After building, serve the compiled modules together on your own trusted origin. Allow same-origin module workers. Import the SDK in a browser module on a secure context, such as loopback or HTTPS.

```js
import { compare } from "/dist/runtime.js";
import { observations } from "/dist/local.js";

const run = await compare({
  offers: [
    { name: "A", cents: 45000, days: 5, approved: true },
    { name: "B", cents: 39900, days: 9, approved: true }
  ],
  budgetCents: 50000,
  maxDays: 7
}, { timeoutMs: 5000 });
console.log(run.winner); // 0, the first offer
console.log(observations(run)); // four metadata events
```

The SDK accepts 1–32 offers. Use distinct trimmed printable ASCII names up to 64 characters, positive whole USD cents up to 100,000,000, 1–365 whole days, and a boolean approval flag. The UI accepts three offers in dollars. The operator supplies approval status. The check does not consult an external system.

A successful comparison returns a run ID, elapsed time, the three checks in role order and a zero-based winner or null. Each check includes per-offer booleans and the original task and result. Full runs contain the offers. Keep them private. Pass an AbortSignal as `signal` for cancellation and an optional `onCheck(role, passed)` callback for progress. Comparisons time out after 5 seconds by default, configurable from 1 through 30,000 ms. At most four comparisons can be active per loaded runtime module. Failed or incomplete comparisons reject and stop the workers.

To embed the rule-based guide, serve [widget.css](public/widget.css)
alongside the compiled modules. Link the stylesheet and import
`/dist/widget.js` as a module. Add `<maple-bot></maple-bot>` to the
page or call `mountAssistant()` once.

## Protocol scope

The offline comparison runtime emits only local `TASK_REQUEST` and `TASK_RESULT` envelopes in a closed subset of [maple.mailbox/0.1](../../docs/mailbox.md). It uses structured addresses, canonical UUIDv4 IDs, UTC whole seconds and one run context. Reply validation checks the reversed route and original identity. Addresses identify local roles and do not authenticate other websites. The comparison runtime has no general mailbox decoder, remote federation, background job or access to other tabs. Custom agents use the separate [trusted module API](PLATFORM.md#run-agents-in-your-application). Never let users or models supply worker URLs.

## Submit work to Core

Use the [scoped portal](PLATFORM.md#pair-and-synchronize) when a job
needs to survive closing the tab. Saving comparison inputs on the
offline page never submits them.

### Durable job sequence

On the [paired portal](PLATFORM.md#sdk-transport-and-identity), the
[SDK](src/sdk.ts) saves up to 100 jobs including receipts per scope.
If sync stops before acknowledgement, retry with the same saved ID.
Core deduplicates within the workspace and principal. No background
sync runs. Closing the page before sync leaves the job local.

```mermaid
sequenceDiagram
    participant Browser
    participant Queue as IndexedDB
    participant Gateway
    participant Core
    participant Worker
    Browser->>Queue: Enqueue job and stable ID
    Browser->>Gateway: Sync pending job with submitter session
    Gateway->>Core: Submit in authenticated scope
    Core-->>Gateway: Receipt
    Gateway-->>Browser: Receipt
    Browser->>Queue: Save receipt
    Note over Browser,Queue: Page can close after submission
    Worker->>Core: Claim work and record result
    Browser->>Gateway: Check receipt with valid session
    Gateway->>Core: Read status
    Core-->>Gateway: State and available result
    Gateway-->>Browser: Display status
```

## Build a portable agent network

[Compare Core and Web workflows](../../docs/workflow-interop.md) with a fixed corpus of chains and parallel groups. The converter produces unbound definitions for review.

[MAPLE Web Networks](NETWORKS.md) turns a JSON graph into a static application with a local support desk. Run parallel routing and policy checks, review a draft and export a content-free trace. Use the signed builder on port 4185 for this separate demo. The SDK supports bounded supervisor decisions, host-provided model and MCP adapters, signed peer responses and text-only review cards. No new extension access is needed.

The [private HTTPS policy desk](NETWORKS.md#private-https-policy-desk) runs three local sites in a disposable Chrome profile. Review a schema-defined form, verify a signed category, approve a real read-only MCP lookup and optionally stream a local Qwen 8B draft. Qualify a signed site copy before use. No customer or partner systems are involved.

## Changes in this checkout

The [unreleased history](../../CHANGELOG.md#unreleased) tracks the browser
pilot, one-time extension controls, private SDK, durable jobs, on-device
inference and Observe. The [Core and Web migration guide](../../docs/workflow-interop.md)
now covers bounded chains and parallel groups. Conversion produces
definitions for review. Bind trusted handlers separately.

Choose a collection mode by what must persist.

| Mode | Storage and operator actions |
|---|---|
| [Page history](#inspect-browser-runs-with-maple-observe) | Inspect recent runs or download unsigned JSON. Nothing streams automatically. |
| [Enterprise](ENTERPRISE.md) | Explicitly sign and collect trusted browser reports or Core batches. Compare adjacent windows in a read-only tenant console, including regression alerts and model costs when usage and prices are known. |
| [Distributed operations](OPERATIONS.md) | Two processes share one host and disk. Producer, viewer and responder grants separate ingestion, inspection and incident handling. Meter local Qwen usage and route alerts to internal queues. |
| [Independent collectors](RESILIENCE.md) | Persist signed events until both disks confirm. Schedule retries and switch reads manually. Choose one incident authority. Provider credential exchange and explicit signed webhook delivery are optional external actions. |

The [three-host job trial](../../docs/qa/web-site-trial.md) recovered
synthetic results after Chrome closed. A separate [collector trial](../../docs/qa/observe-resilience.md)
confirmed 18 events on both sides after a listener outage. Neither trial
establishes automatic failover, recovery from disk loss or a production
availability target. Live identity providers and webhook receivers remain unverified.

## Verification

Run checks from `apps/maple-web` after installing the locked tools.

| Command | Scope and prerequisites |
|---|---|
| `npm test` | Strict TypeScript build, extension build and Node unit tests. |
| `node --test tests/workflow-parity.mjs` | Run after building. Compares the Core and Web workflow corpus. Requires Python 3.10+ with Core dependencies. Set `PYTHON` to the interpreter path if needed. |
| `npm run browser` | On macOS or Linux with Google Chrome and the Python dependencies, a temporary loopback page sends browser messages for Core validation and checks duplicate suppression in a disposable Observe ledger. |
