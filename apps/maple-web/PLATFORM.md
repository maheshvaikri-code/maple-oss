# MAPLE Web SDK and durable jobs

The browser SDK runs trusted, bundled module workers. It can also synchronize selected jobs through a paired loopback gateway. The original offline comparison, extension and Bot pilot keep their existing entry points.

## Declarative networks

See the [network SDK and deployment guide](NETWORKS.md) for `@maple/web/networks`. The private package includes graph validation, conditional parallel runs, supervisor decisions, provider adapters and consent-gated peer replies. The stand-alone CLI builds and verifies a separate static webroot. Network callbacks run in the host unless explicitly bound to a worker.

## Run agents in your application

Use Node 22+ and run `npm ci --ignore-scripts` and `npm run build` in this directory. Serve the compiled ES modules together under `/dist/` on a trusted origin with a same-origin worker policy. Keep the generated declarations next to the JavaScript. Import the following in a module.

```js
import { summarize, registerAgent } from "/dist/sdk.js";
const summary = await summarize([-3, 4, 7]); // {sum: 8, min: -3, max: 7}
const integer = value => {
  if (!Number.isSafeInteger(value)) throw new TypeError("Expected integer");
  return value;
};
const double = registerAgent(new URL("/double.js", location.origin), integer, integer);
const results = await double([2, 3], { timeoutMs: 3000 }); // [4, 6]
```

Put this in your application's `/double.js` module.

```js
import { serveAgent } from "/dist/agents.js";
serveAgent(value => {
  if (!Number.isSafeInteger(value)) throw new TypeError("Expected integer");
  return value;
}, value => value * 2);
```

Select worker URLs in trusted application code only. Workers share the origin's privileges. Never take a script location from a model or user. Calls take 1–8 tasks and return outputs in input order. Eight workers can run per loaded SDK module. Supply an AbortSignal as `signal` or a deadline of 1–30000 ms as `timeoutMs` (default 5000). A failure stops the group. Keep handlers pure, since termination cannot undo side effects. Payloads must be plain JSON up to 16 KiB, depth 16 and 2048 values. The built-in summary computes sum and bounds concurrently for 1–256 integers from −1000000 to 1000000 inclusive.

## Core preparation

Use a dedicated database, Python 3.11+ with Core's durable extra and an approved PostgreSQL login per submitter. Keep workers separate. Set `PYTHONPATH="$PWD:$PWD/../..:$PWD/../maple-bot/src"` and export it. Set `MAPLE_PG_USER`, `MAPLE_PG_DATABASE` and either a private `MAPLE_PG_SOCKET` or `MAPLE_PG_HOST`, `MAPLE_PG_PORT`, `MAPLE_PG_CA` and the login's protected `MAPLE_PG_PASSWORD`. Core verifies the server certificate and host on TCP. Do not expose gateway ports. Only the database link crosses hosts.

For a new dedicated database with existing login roles, run this Python once as the owner.

```python
from maple.durable import Database
import platform_core
db = Database.from_env()
db.install()
platform_core.install(db, "north", "alpha", "runner")
```

Use a separate workspace for each tenant. Avoid owner, operator or approval rights on portal logins. The fixed catalog defines `web.summary@1` (parallel sum and range followed by reduction) and `web.compare@1` (anonymous eligibility and ranking). Custom browser modules never become Core handlers.

## Pair and synchronize

Use a dedicated private browser profile per principal and synthetic data. As the submitter, configure the database environment above, then run the portal from the source checkout.

```sh
pair_dir=$(mktemp -d)
echo "$pair_dir/token"
python3 platform_cli.py serve --realm testlab --workspace north --role submitter --pair-file "$pair_dir/token"
```

Visit the printed address, normally http://127.0.0.1:4175/. Paste the private file contents into the password field. The file is created exclusively in an owner-only directory and removed on orderly shutdown. Stop with Ctrl+C and restart to rotate the 15-minute session. Keep the same origin, deployment realm, workspace, login and profile to rediscover saved jobs. Never reuse a realm for an unrelated deployment. Browser online status is advisory.

**Run locally** computes a summary without uploading. **Queue summary** saves numeric inputs and a random job ID in IndexedDB. This works on an already open paired page after connectivity drops. **Sync pending** sends queued jobs in order after reconnection. Copy the receipt or keep it in the queue. The gateway accepts 60 authenticated calls per minute across sessions. Retry after a minute on throttling. A failed sync stops at the first unacknowledged item. Earlier receipts remain saved. Concurrent or repeated sends use the original ID. Core suppresses duplicates within the same workspace and principal. Changing input requires a new ID.

In a separate process under the worker login, use the same Core database and run

```sh
python3 platform_cli.py worker --workspace north --agent-id desk1 --kind summary
```

One invocation attempts up to three summary claims or one comparison claim. Core schedules competing jobs. Use separate agent IDs for concurrent workers. Repeat until idle or schedule under your existing supervisor. Choose **Check** after the worker runs. A receipt survives page closure, subject to browser storage. **Forget** deletes only the local entry. It cannot cancel submitted work. Clearing the profile loses unsynced jobs and saved receipts. Core has its own retention policy.

## SDK transport and identity

From a browser module on the trusted portal origin, supply the privately delivered token in memory.

```js
import { connect } from "/dist/sdk.js";
const session = await connect(token);
try {
  await session.enqueue({ id: crypto.randomUUID(), kind: "summary", input: { values: [2, 4] } });
  await session.sync();
  for (const { job, receipt } of await session.list()) {
    if (receipt) console.log(await session.status(job.kind, receipt));
  }
} finally {
  session.close();
}
```

The other job kind is `compare`. Its input has positive integer `budgetCents`, `maxDays` and 1–32 ordered `offers` with only `cents`, `days` and boolean `approved`. Money is capped at 100000000 cents and days at 365. A completed comparison returns a zero-based winner or null. No supplier names. The typed SDK exposes `GatewayError.status` for HTTP failures. It does not retry automatically. Network errors can indicate ambiguous delivery. Call sync again with the saved queue. Use `session.remove(id)` for local removal. The queue cap is 100 entries per scope including receipts. No service worker or background sync is installed.

In embedded use a trusted Python host can instantiate `Sessions(realm)` from web_sessions, pass it to `gateway.platform_server(sessions)` and run `serve_forever()`. After authenticating a user through the host, resolve the tenant and a dedicated DurableClient from trusted configuration. Call `sessions.issue(client, role, ttl_seconds=900)` and deliver the handle privately. Issuance and pairing check the Core submitter grant. A reader session restricts that login to its own status reads. A submitter may additionally submit. Never share the login between users. Host logout should call `sessions.revoke(token)` to reject subsequent requests. Client close only drops local credentials. Up to 256 live sessions per registry. No built-in external identity provider, public HTTP ingress or tenant administration.

The v1 JSON endpoints are POST-only at the exact portal origin. Send a Bearer handle. Session takes an empty object. Submit takes the job plus server-provided scope. Status takes scope, kind and receipt. Requests are capped at 16 KiB. A missing or expired session returns 401, forbidden authority 403, invalid jobs or inaccessible receipts 400, throttling 429 and backend failures 503. No credential belongs in a URL. Only use trusted local code. Other scripts or people with access to the same browser profile can read IndexedDB. Scopes partition records and do not encrypt them. The offline page cannot cold-start without the local server.

## Build and qualify

Run `npm run pack:sdk` to create a private local SDK archive under dist. Install that archive by path or serve its ES modules together. Preserve agent-worker.js alongside agents.js. The archive contains the browser library only. Run `npm test`, `npm run browser`, `npm run outbox` and `npm run connected` from source. Set PYTHON to the Core interpreter. The existing connected guide explains PostgreSQL unit tests.

For the full browser trial use only disposable databases. Provision login roles alpha, peer, beta and runner. As owner after db.install(), run platform_core.install for north with alpha and runner, and south with beta and runner. Grant peer submitter on north using db.grant. Set MAPLE_PLATFORM_TRIAL=1 and the Core database environment with MAPLE_PG_USER=alpha. For TCP supply test passwords via TRIAL_ALPHA, TRIAL_PEER, TRIAL_BETA and TRIAL_RUNNER. Run `python3 tests/platform_trial.py` with Chrome installed. The trial submits synthetic jobs, simulates offline operation and discards a successful response before replay. Remove the temporary environment and stop test services after verification.

## Browser-native inference

Open [the offline desk](http://127.0.0.1:4173/desk) after `npm start`. Try “I was charged twice” or “Where is my package?” in the support-team example. Select automatic, WebGPU only or WebAssembly only. The desk displays the engine that returned the result. An uncertain answer calls for manual review. No ticket is routed, stored by the application or sent to a provider.

The private v0.2.0-dev.0 package includes both engines. Serve all the modules side by side without renaming the files. Use a secure context and a same-origin module worker policy. The included server permits WebAssembly compilation only in the response policy of `/dist/inference-worker.js`. It retains `connect-src 'none'` on the desk and worker. Keep the fixed module and shader trusted. No general script evaluation is required. The paired Core portal does not serve these optional modules. Use the offline desk or your own trusted SDK host.

```js
import { classifyTicket, linearScores } from "/dist/sdk.js";
const suggestion = await classifyTicket("Reset my password", { backend: "auto" });
const result = await linearScores([[1, -2], [3, 1]], [2, 1], { backend: "wasm" });
// result.scores is [0, 7]
```

Both functions accept an optional `backend` of `auto`, `wasm` or `webgpu`, an AbortSignal named `signal` and `timeoutMs` from 1 to 30000, default 8000. The deadline includes loading the optional modules. Cancellation stops waiting and prevents late dispatch. The browser may finish fetching a module. Automatic mode tries WebGPU with a four-second GPU budget and can fall back locally to WebAssembly within the overall deadline. An explicit engine request fails if that engine is unavailable. No cloud fallback. Use `npm run inference` for Chrome verification.

`linearScores` accepts 2–8 rows and one matching vector of 1–128 features. Use dense arrays of finite numbers within ±100. Each score is the row's dot product with the vector. The payload uses packed doubles within the existing 16 KiB cap. WebGPU uses 32-bit arithmetic and WebAssembly uses 64-bit arithmetic. Floating-point results can vary, especially near decision boundaries. The caller supplies the numbers, never executable kernels.

`classifyTicket` takes 1–500 printable characters and returns model, backend and label. The bundled `maple-ticket-en-v1` computes cosine similarity to three class centroids learned from 36 synthetic English support examples. It uses binary word features and ignores selected generic terms. It returns uncertain below 0.1 similarity or when the next team scores at least 40% of the best score. Labels are billing, access, delivery and uncertain. Similarities are not probabilities. This is a small classification example with limited vocabulary. It cannot generate text or assess real customer cases reliably. Use synthetic examples only.
