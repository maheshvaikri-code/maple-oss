import {
  mcpChannel,
  peerChannel,
  peer,
  runNetwork,
  readTool,
  reviewForm,
  streamChat,
  type Handler,
} from "./networks.js";

const el = (id: string) => document.getElementById(id)!;
const topics = ["Billing", "Access", "Delivery"];
type Profile = {
  peerOrigin: string;
  mcpOrigin: string;
  origin: string;
  schema: unknown;
  qwen: boolean;
  nonce: string;
  publicKey: string;
};
let current: AbortController | undefined;

function state(name: string, title: string, detail = "") {
  el("workspace").dataset.state = name;
  el("state").textContent = title;
  el("detail").textContent = detail;
  el("consent").hidden = name !== "peer" && name !== "tool";
  el("cancelLive").hidden = name !== "working" && name !== "streaming";
}
function consent(
  signal: AbortSignal,
  kind: "peer" | "tool",
  description: string,
) {
  signal.throwIfAborted();
  state(
    kind,
    kind === "peer" ? "Verify the category?" : "Read the policy?",
    description,
  );
  el("allow").focus();
  return new Promise<boolean>((resolve) => {
    const expiry = performance.now() + 30000;
    const timer = setTimeout(() => finish(false), 30000);
    function cancel() {
      finish(false);
    }
    function finish(allowed: boolean) {
      clearTimeout(timer);
      signal.removeEventListener("abort", cancel);
      el("allow").onclick = el("deny").onclick = null;
      if (!signal.aborted) state("working", "Checking request…");
      resolve(allowed && performance.now() < expiry && !signal.aborted);
    }
    signal.addEventListener("abort", cancel, { once: true });
    el("allow").onclick = () => finish(true);
    el("deny").onclick = cancel;
  });
}
async function generate(
  config: Profile,
  category: string,
  controller: AbortController,
) {
  if (current !== controller || controller.signal.aborted || !config.qwen)
    return;
  el("generate").hidden = true;
  el("generate").onclick = null;
  state("streaming", "Drafting locally…", "Partial text is provisional.");
  const signal = AbortSignal.any([
    controller.signal,
    AbortSignal.timeout(32000),
  ]);
  try {
    const response = await fetch("/draft", {
      method: "POST",
      credentials: "omit",
      redirect: "error",
      signal,
      headers: {
        "content-type": "application/json",
        "x-maple-token": config.nonce,
      },
      body: JSON.stringify({ category }),
    });
    if (
      !response.ok ||
      !response.body ||
      !response.headers.get("content-type")?.startsWith("text/event-stream")
    )
      throw Error();
    const output = await streamChat(
      response.body,
      "qwen3-8b",
      512,
      (delta) => {
        if (current === controller && !signal.aborted)
          el("draft").append(document.createTextNode(delta));
      },
      signal,
    );
    if (current !== controller) return;
    signal.throwIfAborted();
    el("usage").textContent = "Qwen 8B · " + output.tokens + " total tokens";
    state(
      "complete",
      "Draft ready for review",
      "Nothing has been sent to a customer.",
    );
  } catch {
    if (current !== controller) return;
    el("draft").replaceChildren();
    el("usage").textContent = "";
    state(
      "error",
      "Draft unavailable",
      "The local policy remains available. Reset to try again.",
    );
  }
}

async function execute(config: Profile, key: CryptoKey, category: string) {
  const controller = new AbortController();
  current = controller;
  let denied = false;
  const ask = async (
    signal: AbortSignal,
    kind: "peer" | "tool",
    description: string,
  ) => {
    const allowed = await consent(signal, kind, description);
    denied = !allowed;
    return allowed;
  };
  try {
    if (!topics.includes(category)) throw Error();
    const verify = peer(
      { address: "catalog#partner.localhost", capability: "lookup", key },
      async (req) =>
        ask(
          controller.signal,
          "peer",
          "Send “" +
            req.input +
            "” and a request ID to " +
            config.peerOrigin +
            ". Then connect to " +
            config.mcpOrigin +
            " to list tools. Approval expires in 30 seconds.",
        ),
      peerChannel(config.peerOrigin),
    );
    const lookup: Handler = async ({ results, signal }) => {
      if (results.verify !== category) throw Error();
      el("badge").textContent = "Category signature verified";
      const text = await readTool(
        "lookup",
        { category },
        mcpChannel(config.mcpOrigin),
        async (name, args) =>
          ask(
            signal,
            "tool",
            "Run " +
              name +
              " with “" +
              args.category +
              "” on " +
              config.mcpOrigin +
              ". Approval expires in 30 seconds.",
          ),
        signal,
      );
      return { text, tokens: 0 };
    };
    const report = await runNetwork(
      {
        version: 1,
        name: "policy-desk",
        timeoutMs: 60000,
        maxSteps: 2,
        maxTokens: 2,
        nodes: [
          { id: "verify", capability: "verify", after: [] },
          { id: "lookup", capability: "lookup", after: ["verify"] },
        ],
        output: "lookup",
      },
      category,
      new Map([
        ["verify", verify],
        ["lookup", lookup],
      ]),
      { signal: controller.signal },
    );
    if (current !== controller) return;
    el("evidence").textContent = report.output;
    el("model").hidden = !config.qwen;
    if (config.qwen) {
      el("generate").hidden = false;
      el("generate").onclick = () =>
        void generate(config, category, controller);
    }
    state(
      "ready",
      "Policy retrieved",
      category + " · Signed category and approved tool read.",
    );
  } catch {
    if (current !== controller) return;
    controller.abort();
    if (denied)
      state("denied", "Request declined or expired", "Reset to start again.");
    else
      state("error", "Request failed", "Check the local services and reset.");
  }
}
async function start() {
  if (location.protocol !== "https:" || location.hostname !== "desk.localhost")
    throw Error();
  const res = await fetch("/profile.json", {
    credentials: "omit",
    redirect: "error",
    signal: AbortSignal.timeout(5000),
  });
  if (!res.ok) throw Error();
  const config: Profile = await res.json();
  if (
    config.origin !== location.origin ||
    !/^https:\/\/partner\.localhost:\d+$/.test(config.peerOrigin) ||
    !/^https:\/\/tools\.localhost:\d+$/.test(config.mcpOrigin) ||
    typeof config.qwen !== "boolean" ||
    !/^[a-f0-9]{64}$/.test(config.nonce)
  )
    throw Error();
  const key = await crypto.subtle.importKey(
    "spki",
    Uint8Array.from(atob(config.publicKey), (c) => c.charCodeAt(0)),
    "Ed25519",
    false,
    ["verify"],
  );
  function reset() {
    current?.abort();
    current = undefined;
    for (const id of ["draft", "evidence", "badge", "usage"])
      el(id).replaceChildren();
    el("model").hidden = true;
    el("generate").onclick = null;
    const form = reviewForm(
      config.schema,
      (data) => void execute(config, key, data.category),
    );
    el("proposal").replaceChildren(form);
    state(
      "idle",
      "Choose a category",
      "Review the destination and the data before each request.",
    );
  }
  el("reset").onclick = reset;
  el("cancelLive").onclick = () => {
    reset();
    state("cancelled", "Cancelled", "Start another request when ready.");
  };
  window.addEventListener("pagehide", reset);
  reset();
}
start().catch(() =>
  state(
    "error",
    "Connected profile unavailable",
    "Start the signed HTTPS lab and reload.",
  ),
);
