# MAPLE Web Network

Define a graph once. The signed desk and private SDK run it directly. [Studio](NETWORK-LAB.md) checkpoints each completed wave in the browser for recovery and supervised handoff. Both paths validate the same fields and require a trusted handler for each capability. The graph contains no version selector.

| Execution | Nodes and step budget | Token budget | Text limit | Timeout |
| --- | ---: | ---: | ---: | --- |
| Direct | 16 | 16,384 | 16,384 characters | 60 seconds per run |
| Studio | 64 | 65,536 | 4,096 characters | 60 seconds per wave |

A skipped node consumes no steps. If a ready wave exceeds the remaining step budget, no handler in that wave starts. Studio holds the run for inspection. For portability, stay within both sets of limits and register the same handlers.

For older private fixtures, remove the graph’s `version` field and supply `maxSteps` if missing. Rebuild and re-sign signed sites. Start Studio in a fresh disposable profile because earlier checkpoints use a different shape. Keep existing signing and event metadata intact.

Turn a data-only workflow into a self-contained browser application. The starter uses a local ticket classifier, a rule check and a deterministic draft. It has no account, order, sending or background privileges. Use synthetic examples. This private preview runs independently of the extension and the connected Core portal.

## Build your first desk

Use Node 22+ in a trusted checkout. The SDK tarball provides library modules only. Use the checkout for the CLI, tests and linked sources. Run these POSIX commands from the repository root. Each directory under the temporary lab must be new. The signing key stays outside the site.

```sh
cd apps/maple-web
npm ci --ignore-scripts
npm run build
lab=$(mktemp -d)
npm run web -- init "$lab/project"
npm run web -- validate "$lab/project"
npm run web -- keygen "$lab/keys"
npm run web -- build "$lab/project" "$lab/site" --key "$lab/keys/private.pem"
npm run web -- verify "$lab/site" --public "$lab/keys/public.pem"
npm run web -- serve "$lab/site" --public "$lab/keys/public.pem" --port 4185
```

Open [your local desk](http://127.0.0.1:4185/) and choose **Billing**, **Access** or **Delivery**. Run the network, inspect each step and review the draft. Try “violet zebra” for a manual review. Use **Export trace** for newline-delimited [Observe](../../docs/observe.md) v1 events. Check **Clear** removes the page’s input, output and trace. Stop the server with Ctrl+C. Keep the public key pin separate from the webroot. Protect or retire test keys per local policy.

```mermaid
flowchart LR
    Graph["network.json"] --> Validate["Validate dependencies and budgets"]
    Validate --> Build["Build selected assets"]
    Key["Private key"] --> Build
    Build --> Site["Signed static site"]
    Site --> Verify["Verify exact file set and signature"]
    Pin["Pinned public key"] --> Verify
    Verify --> Server["Serve verified bytes on loopback"]
    Server --> Tab["Browser network"]
```

The launcher accepts only GET and HEAD on its loopback host. It serves a verified in-memory snapshot, so changes on disk require a rebuild to a fresh directory and a new server. Set port 0 to allocate a free port. For an unsigned practice build omit both key options. Hashes alone cannot establish who built a site. Keep `--public` mandatory in any workflow relying on authenticity. Obtain the pin from a trusted administrator. Sign only reviewed assets and recheck the version to prevent replay of an older valid bundle.

The output contains `index.html`, `agent-manifest.json`, `network.json`, browser modules, styles, license materials, `integrity.json` and, for a signed build, `integrity.sig`. These are public artifacts. Keep secrets and real inputs out of definitions and filenames. The manifest names the entry module and network file. It is a MAPLE-specific format. No HOCON or third-party discovery conformance is claimed.

To serve under an existing trusted static origin, first verify the bundle offline and deploy the exact bytes together with the response policies in [deploy.mjs](deploy.mjs). A generic static host does not verify signatures on its own. Use a dedicated origin, correct module MIME types and the same worker, frame and network restrictions. Trust every script on that origin. The runtime cannot protect itself from a compromised host.

## Change the graph

Edit the generated project’s `network.json`. The following is a complete starter definition.

```json
{
  "name": "support-desk",
  "timeoutMs": 15000,
  "maxSteps": 8,
  "maxTokens": 2048,
  "nodes": [
    {"id": "route", "capability": "classify", "after": []},
    {"id": "policy", "capability": "policy", "after": []},
    {"id": "draft", "capability": "draft", "after": ["route", "policy"]}
  ],
  "output": "draft"
}
```

```mermaid
sequenceDiagram
    participant U as Operator
    participant R as Browser runtime
    participant W as Classifier worker
    participant P as Policy function
    participant D as Draft function
    U->>R: Run synthetic ticket
    par Independent checks
        R->>W: Score ticket locally
        W-->>R: Route or uncertain
    and
        R->>P: Check sensitive patterns
        P-->>R: Clear or review
    end
    R->>D: Join direct results
    D-->>R: Suggested response or manual review
    R-->>U: Render text and timing evidence
```

| Control | Contract |
|---|---|
| Node IDs and capabilities | Lowercase slugs up to 64 characters. Each ID is unique. All nodes contribute to the output. Reject cycles and missing references. |
| Timing | 1–60,000 ms per run. Cancellation ends the wait. Trusted handlers must honor AbortSignal. Synchronous code cannot be preempted. |
| Limits | 1–16 nodes and 1–16 dispatched steps. Each ready wave splits the remaining 1–16,384 token budget. The starter reports mock code-point units separately from real model usage. |
| Inputs | Strings up to 16,384 UTF-16 units in the SDK. The desk limits tickets to 500 printable characters. Each handler receives the original input plus its direct, completed dependencies. |
| Conditions | Add `"when":{"node":"policy","equals":"clear"}` to a node that depends on policy. Omit the condition to run unconditionally. With a condition, a missing or nonmatching dependency result skips the node. Joins may run with fewer results. Skipping the final output fails the run. |
| Built-ins | `classify` runs the local model, `policy` checks a few example patterns, `echo` returns text and `draft` requires routing and policy evidence for a suggested response. The policy example cannot detect every secret. |
| Failure | An unavailable capability fails before dispatch. A failed step cancels its siblings. Runs are volatile, with no implicit replay or undo. For persisted work see [scoped durable sync](PLATFORM.md). |

The trace uses the synthetic tenant `demo` and producer `web`. All emitted agent and workflow records share a trace ID. The operator owns downloaded trace files and their retention. Clear cannot remove downloaded copies. Event names come from the graph, so use opaque identifiers. This preview does not automatically sign or upload the trace.

## Build a custom browser application

Run `npm run pack:sdk`. The private archive in dist exposes `@maple/web/networks` for bundlers. In a served bundle import the same entry using a relative path. Register trusted handlers at startup. The CLI starter only accepts its four built-ins. A custom application owns its registry, credential handling and host policies.

```js
import { runNetwork } from "./networks.js";

const network = {
  name: "greeting", timeoutMs: 1000, maxSteps: 1, maxTokens: 8,
  nodes: [{ id: "hello", capability: "greet", after: [] }], output: "hello"
};
const registry = new Map([
  ["greet", async ({ input }) => ({ text: "Hello " + input, tokens: 0 })]
]);
const result = await runNetwork(network, "MAPLE", registry, {
  onEvent: ({ id, state }) => console.log(id, state)
});
console.log(result.output);
```

| SDK entry | Application contract |
|---|---|
| [runNetwork, validateNetwork](src/network.ts) | Run a detached validated graph. Supply a signal and a trusted event callback. Use `registerAgent` from the existing [worker SDK](PLATFORM.md) for CPU work. A handler runs on the page unless explicitly delegated. |
| [supervisor](src/supervisor.ts) | A decision handler returns JSON text containing either `{"answer":"…"}` or `{"delegate":"lookup","input":"…"}`. Up to four distinct pre-registered delegates, once each, with one final decision. The supervisor occupies one outer step. All internal calls share the remaining token allowance. |
| [mockModel and complete](src/providers.ts) | Offline echo or a non-streaming OpenAI-compatible chat completion via an injected transport. Returned usage must match prompt plus completion tokens. The transport must enforce spending limits before calling a provider. Rejection after a response cannot reverse provider costs. |
| [readTool](src/providers.ts) | MCP 2025-06-18. A fresh session initializes, lists a single page of tools and calls one explicitly approved read-only tool with a flat string schema. The host authenticates the server, restricts eligible tools and enforces response size and deadlines. A read-only hint is a declaration by that server. |
| [peer](src/peers.ts) | Pin a lowercase mailbox address, capability and Ed25519 verification key outside the response. Require a fresh affirmative consent callback within 30 seconds. Verify a signature covering the request ID, address, capability, input and returned text. Host transport supplies authentication and confidentiality. This private receipt is separate from a Core delivery ACK. |
| [reviewCard](src/cards.ts) | Render a text title, body and optional list of up to eight items. Unknown fields fail. No raw markup, links or executable actions. |

See the [integrated browser example](tests/connected-network.mjs) for model-driven delegation, signed peer data and approved tool reads. The injected model gateway, peer and tool transports are application code. No connection to a partner, provider or MCP server is opened by the static desk.

## Verify

Run `npm test` for unit and CLI checks, then `npm run networks` with Chrome installed. The latter builds a fresh signed site, starts an ephemeral loopback listener and checks a completed run, cancellation, safe rendering and trace export. By default all provider calls use fixtures. To test the operator’s fixed synthetic question against a local Qwen server at `127.0.0.1:6930`, run `MAPLE_TEST_NETWORK_QWEN=1 npm run networks`. The test host bridges one tightly checked request. It never forwards desk input. Partner and MCP responses remain synthetic.

## Private HTTPS policy desk

Use Chrome, OpenSSL on PATH and the Node 22+ checkout. Build a signed site as above and stop before the static serve command. For a supplied preview set `site` and `pin` to its unpacked site directory and independently trusted public key. Keep the key outside the site. Never accept a key solely because it came with a download.

```sh
site="$lab/site"
pin="$lab/keys/public.pem"
npm run qualify -- "$site" --public "$pin"
npm run lab -- "$site" --public "$pin" --open
```

To include the local model, close the desk and use the following commands. No model is contacted by the launcher until you choose **Generate draft**. Qualification with the environment flag makes a real synthetic model request.

```sh
MAPLE_TEST_NETWORK_QWEN=1 npm run qualify -- "$site" --public "$pin"
npm run lab -- "$site" --public "$pin" --open --qwen
```

Choose Billing, Access or Delivery and select **Review request**. Review the destination and choose **Allow once** or **Decline**. A second approval permits one policy read. Both expire after 30 seconds within a 60-second workflow. Use **Reset** to clear the page and start again. Closing the disposable Chrome window or pressing Ctrl-C stops the lab. Reopen it for fresh TLS keys and ports. If setup fails, check Chrome and OpenSSL availability and rebuild older static-only bundles. Never disable certificate checking globally.

```mermaid
flowchart LR
  Pin[Trusted public key] --> Launcher[Verify signed snapshot]
  Launcher --> Desk[desk.localhost]
  Desk -->|HTTPS approved category| Peer[partner.localhost]
  Desk -->|HTTPS MCP session| Tools[tools.localhost]
  Desk -->|Optional same-origin draft| Relay[Loopback relay]
  Relay -->|Fixed policy only| Qwen[Qwen 8B on port 6930]
```

The launcher binds three ephemeral HTTPS listeners on 127.0.0.1. Chrome trusts only these temporary certificate exceptions in its private session. The operating system trust store is unchanged. The launcher supplies a runtime profile and peer key over HTTPS. The site signature covers the static assets. The connected flow is fixed independently of the offline network.json graph. The peer signs the category receipt. The MCP policy comes from the local TLS service.

```mermaid
sequenceDiagram
  actor User
  participant Desk
  participant Peer
  participant MCP
  participant Relay
  User->>Desk: Review category and approve sharing
  Desk->>Peer: Category, address, capability and fresh ID
  Peer-->>Desk: Signed category
  Desk->>Desk: Verify receipt and match category
  Desk->>MCP: Initialize, notify initialized, list tools
  MCP-->>Desk: Read-only lookup schema
  User->>Desk: Approve this lookup
  Desk->>MCP: Call lookup with category
  MCP-->>Desk: Policy text
  opt Model enabled and user requests a draft
    Desk->>Relay: Category
    Relay-->>Desk: Provisional text, stop, usage and DONE
    Desk-->>User: Advisory draft or clear incomplete text
  end
```

- The SDK exports [reviewForm and validateForm](src/forms.ts) for bounded required select and text fields from data. The sample schema is supplied by the launcher. The model cannot author executable UI or trigger requests.
- [peerChannel and mcpChannel](src/channels.ts) use exact HTTPS origins without credentials or redirects. The MCP service implements a narrow 2025-06-18 JSON response profile with empty client capabilities and a single-use read. Sessions expire after 60 seconds. Duplicate category IDs are refused for two minutes. State disappears on restart.
- [streamChat](src/stream.ts) consumes a single-choice chat event stream. Render deltas as provisional text and clear on failure. The relay selects fixed policy text from the category and calls qwen3-8b at 127.0.0.1:6930/v1/chat/completions directly. It allows one active request, six starts per minute, 128 generated tokens, 30 seconds and 1 MiB. The client checks reported usage against 512 total tokens. Disconnect closes the upstream request. Model-side retention and compute cancellation depend on the operator’s server.
- Qualification verifies the candidate before copying it, exercises the copy in Chrome and corrupts only that disposable copy. Without a site and pin it builds a fresh signed fixture. Record the printed integrity.json SHA-256 and whether Qwen ran.
- Trust the local machine, launcher, signer and model service. Origin checks and temporary keys do not isolate hostile local processes. Only synthetic labels are supported. No public deployment, partner authentication, durable receipts, extension permissions or customer delivery are provided by this profile.
