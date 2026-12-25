# MAPLE Web

See [resilience](RESILIENCE.md) for independent collector disks, durable delivery, identity exchange and incident webhooks.

See [distributed operations](OPERATIONS.md) for paired collectors, scoped roles, local Qwen metering and incident routing.

Compare three offers on a local page. Cost, delivery and approval checks run in separate browser workers. MAPLE Web recommends the cheapest offer that passes all three checks. If prices tie, earlier delivery wins, then input order. The result is advisory. The default page needs no model, extension or account. No mode can place orders.

See the [Web SDK and durable workflow guide](PLATFORM.md) for reusable agents, scoped sessions and offline synchronization. With the local server running, open the [workflow desk](http://127.0.0.1:4173/desk) for a two-agent numeric example and [on-device support-ticket classification](PLATFORM.md#browser-native-inference) using WebGPU or WebAssembly.

## Start

Use Node.js 22 or newer. From the repository root run

```sh
cd apps/maple-web
npm ci --ignore-scripts
npm start
```

Open [the local workspace](http://127.0.0.1:4173/). The initial comparison uses examples. Raise the delivery limit from 7 to 12 days to make a cheaper offer eligible. Lower the budget to $3,800 to see the no-match state. Change the numbers and run again. Stop the server with Ctrl+C.

Open **MAPLE Bot** and ask about budgets, deadlines, approval, privacy or checkpoints. This built-in guide uses local rules. For another trusted page, serve the compiled modules and `public/widget.css` together, link the stylesheet and import `/dist/widget.js` as a module. Add `<maple-bot></maple-bot>` to the page or call the module's `mountAssistant()` once. The [connected pilot guide](CONNECTED.md) covers Python Bot, local Qwen and durable comparisons.

## Inspect browser runs with MAPLE Observe

The [Enterprise operator guide](ENTERPRISE.md) covers signed collection from multiple producers, persistent tenant history, model costs and regression alerts.

Expand **MAPLE Observe** below the results on the [comparison page](http://127.0.0.1:4173/) or [workflow desk](http://127.0.0.1:4173/desk). Select a row to see its full trace ID, start time, elapsed time, status, evaluation and agent checks. Each page tracks its own latest 50 completed attempts, newest first. The comparison page runs its example automatically.

| Workflow | What the checks mean |
|---|---|
| Comparison | Recompute budget, deadline and approval decisions and independently rank eligible offers. A correct no-match earns a pass with status `miss`. Wrong agent results or a wrong winner earn `mismatch`. Timings include worker startup and messaging. |
| Numeric summary | Recompute sum and range against the input. Sum and bounds have separate grades. |
| Ticket classification | Show which engine ran. `review` means the classifier abstained. Predictions are unscored because the page has no ground truth. |

A dash means per-agent timing is unavailable. P50 and P95 use the nearest rank across all retained attempts, including failures, timeouts and cancellations. They measure elapsed time from local dispatch through evaluation. Parallel worker durations overlap. The failure count includes timeouts. Cancelled attempts count separately. Only scored workflows count as evaluated. Traces exclude form edits and rejected comparison or numeric inputs before dispatch, remote jobs and chat. These local workers report no LLM token usage.

**Download JSON** saves an unsigned snapshot of the visible history and window metrics. The file contains operational metadata including trace IDs, time, outcomes and checks. It omits supplier details, input values, ticket text, prediction labels, raw errors and credentials. **Export metrics** on the comparison page still produces four Core Observe v1 events for the current comparison. Match their `trace_id` to the local run ID. The history snapshot is a separate diagnostic format.

**Clear history** also excludes attempts already in flight. Leaving or reloading the page clears the window. Downloads remain on your device. Observe adds no background transmission, durable audit store or browser permissions. Run `npm run observe` with local Chrome installed to verify the dashboard. See [qualification](../../docs/qa/web-observe.md).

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

## Storage and export

Choose Save to replace the one local input checkpoint. Restore loads those inputs for a fresh run. Clear saved removes the checkpoint. Reloading starts the example without automatically reading saved offers. A checkpoint is not a suspended execution. Closing the page ends local browser work. A comparison already sent to Core can still finish. Browser settings or eviction may remove saved data.

Keep the origin private and use non-sensitive test data. Any code running under the same origin can access its IndexedDB. Stored input is revalidated when restored. No browser storage is a security boundary between people using the same profile. Clear data before sharing the device.

Export metrics produces a local JSON array for MAPLE Observe. The workflow and three agent events use a random trace ID, fixed role names and millisecond timings. A completed check can correctly reject an offer. No eligible offer produces workflow status `miss`. No supplier data, prices or task payloads are exported. Files are unsigned and for local inspection only. Do not accept an unauthenticated download as evidence from a remote tenant.

## Protocol scope

The SDK emits only local `TASK_REQUEST` and `TASK_RESULT` envelopes in a closed subset of [maple.mailbox/0.1](../../docs/mailbox.md). It uses structured addresses, canonical UUIDv4 IDs, UTC whole seconds and one run context. Reply validation checks the reversed route and original identity. Addresses identify local roles and do not authenticate other websites. The SDK includes no general mailbox decoder, remote federation, arbitrary code execution, background job or access to other tabs.

## Verification

Run `npm test` for the strict build and Node tests. Run `npm run browser` on macOS or Linux with Google Chrome installed and the repository's Python dependencies available. Set PYTHON to the interpreter path if needed. This drives only a temporary loopback test page. It validates real browser messages with Python Core and checks duplicate suppression in a disposable Observe ledger.
