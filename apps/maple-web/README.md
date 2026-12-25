# MAPLE Web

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

## Review offers in Chromium

Keep the offline demo running. In a second terminal under `apps/maple-web`, run `npm run extension`. In a disposable Chromium profile, enable developer mode at `chrome://extensions`, choose **Load unpacked**, and select `apps/maple-web/dist/extension`. On the exact [demo page](http://127.0.0.1:4173/), complete a comparison. Click the extension icon and then **Read demo offers**. The popup lists supplier names, prices, lead times and reported approval flags by price. Check budget and deadline eligibility on the page itself.

The extension uses a temporary active-tab grant and scripting permission. It reads only the main frame's structured snapshot on request. Edits clear that snapshot. Other URLs, fragments and the connected gateway are excluded. No host permissions, background process, page writes or network requests. Use only a trusted demo at that address. Remove the development extension after use.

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
