import { classifyTicket } from "./sdk.js";
import { reviewCard } from "./cards.js";
import { mockModel } from "./providers.js";
import {
  runNetwork,
  validateNetwork,
  type Handler,
  type Network,
  type RunEvent,
} from "./network.js";

const byId = (id: string) => document.getElementById(id)!;
const button = (id: string) => byId(id) as HTMLButtonElement;
const ticket = byId("ticket") as HTMLTextAreaElement;
const result = byId("result");
const examples = document.querySelectorAll<HTMLButtonElement>("[data-example]");
const labels = new Map<string, string>([
  ["classify", "Classify ticket"],
  ["policy", "Check policy"],
  ["draft", "Prepare draft"],
  ["echo", "Echo input"],
]);
const replies = new Map([
  [
    "access",
    "Use the password reset option on the sign-in page. Please keep passwords and verification codes private.",
  ],
  [
    "billing",
    "Please check the invoice date and amount. A billing specialist can review the charge. Do not share card details.",
  ],
  [
    "delivery",
    "Please check your delivery confirmation and the carrier’s latest update. Our delivery team can investigate missing packages.",
  ],
]);
const handlers = new Map<string, Handler>([
  [
    "classify",
    async ({ input, signal }) => ({
      text: (await classifyTicket(input, { signal })).label,
      tokens: 0,
    }),
  ],
  [
    "policy",
    async ({ input }) => ({
      text: /\b(?:password is|my pin|credit card number|security code)\b|\d{6}/i.test(
        input,
      )
        ? "review"
        : "clear",
      tokens: 0,
    }),
  ],
  ["echo", async ({ input }) => ({ text: input, tokens: 0 })],
  [
    "draft",
    async ({ results, maxTokens }) => {
      const inputs = (kind: string) =>
        graph!.nodes
          .filter((n) => n.capability === kind && Object.hasOwn(results, n.id))
          .map((n) => results[n.id]);
      const routes = inputs("classify");
      const policy = inputs("policy");
      const answer =
        policy.length === 1 &&
        policy[0] === "clear" &&
        replies.has(routes[0]) &&
        routes.length === 1
          ? routes[0] + " · " + replies.get(routes[0])
          : "Manual review · Check the request before responding.";
      const proposal = mockModel(answer, maxTokens);
      if (proposal.text !== "Mock: " + answer)
        throw new Error("Incomplete draft");
      return proposal;
    },
  ],
]);
const rows = new Map<string, HTMLLIElement>();
let graph: Network | undefined;
let active: AbortController | undefined;
let records: string[] = [];
function status(state: string, message: string) {
  byId("desk").dataset.state = state;
  byId("status").textContent = message;
  const busy = state === "running";
  ticket.disabled = busy;
  examples.forEach((b) => (b.disabled = busy));
  button("run").disabled = busy || !graph || !ticket.value.trim();
  button("run").hidden = busy;
  button("cancel").hidden = !busy;
  button("export").disabled = busy || !records.length;
}
function paint(event: RunEvent) {
  const row = rows.get(event.id)!;
  row.dataset.status = event.state;
  row.lastElementChild!.textContent =
    event.state +
    (event.state === "completed" ? " · " + event.durationMs + " ms" : "");
}
function reset() {
  active?.abort();
  active = undefined;
  records = [];
  result.replaceChildren();
  for (const row of rows.values()) {
    row.dataset.status = "ready";
    row.lastElementChild!.textContent = "Ready";
  }
  if (graph) {
    byId("summary").textContent =
      graph.maxSteps +
      " step limit · " +
      graph.timeoutMs / 1000 +
      " s deadline";
    status("ready", "Ready");
  }
}
async function load() {
  try {
    const response = await fetch("./network.json", {
      redirect: "error",
      credentials: "omit",
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) throw Error();
    const network = validateNetwork(await response.json());
    for (const node of network.nodes) {
      if (!handlers.has(node.capability)) throw Error();
      const row = document.createElement("li");
      const info = document.createElement("div");
      const name = document.createElement("strong");
      const detail = document.createElement("small");
      name.textContent = labels.get(node.capability)!;
      detail.textContent =
        node.id +
        (node.after.length
          ? " · after " + node.after.join(", ")
          : " · parallel entry");
      info.append(name, detail);
      row.append(info, document.createElement("span"));
      rows.set(node.id, row);
    }
    byId("nodes").replaceChildren(...rows.values());
    byId("name").textContent = network.name
      .replaceAll("-", " ")
      .replace(/^./, (c) => c.toUpperCase());
    document.title = byId("name").textContent + " · MAPLE";
    byId("count").textContent = network.nodes.length + " steps";
    graph = network;
    reset();
  } catch {
    byId("summary").textContent = "Check the bundle and reload.";
    status("error", "Network unavailable");
  }
}
async function run() {
  const plan = graph;
  if (!plan || active || !ticket.value.trim()) return;
  reset();
  const control = new AbortController();
  active = control;
  status("running", "Running");
  const trace = crypto.randomUUID();
  const start = performance.now();
  const record = (
    kind: string,
    agent: string,
    outcome: string,
    duration: number,
  ) => {
    records.push(
      JSON.stringify({
        version: 1,
        tenant: "demo",
        producer: "web",
        trace_id: trace,
        event_id: crypto.randomUUID(),
        timestamp_ms: Date.now(),
        kind,
        agent,
        status: outcome,
        workflow: plan.name,
        duration_ms: Math.round(duration),
      }),
    );
  };
  const elapsed = () => Math.round(performance.now() - start);
  try {
    const report = await runNetwork(plan, ticket.value, handlers, {
      signal: control.signal,
      onEvent(event) {
        if (active !== control) return;
        paint(event);
        if (event.state === "completed" || event.state === "failed")
          record(
            "agent",
            event.id,
            event.state === "completed"
              ? "ok"
              : control.signal.aborted
                ? "cancelled"
                : "error",
            event.durationMs,
          );
      },
    });
    if (active !== control) return;
    control.signal.throwIfAborted();
    const output = plan.nodes.find((n) => n.id === plan.output)!;
    result.replaceChildren(
      reviewCard({
        title:
          output.capability === "draft"
            ? "Suggested response"
            : "Network output",
        body: report.output,
      }),
    );
    byId("summary").textContent =
      report.steps +
      " steps · " +
      elapsed() +
      " ms · " +
      report.tokens +
      " mock units";
    record("workflow", plan.name, "ok", elapsed());
    status("success", "Ready for review");
  } catch (error) {
    if (active !== control) return;
    const cancelled = control.signal.aborted;
    record("workflow", plan.name, cancelled ? "cancelled" : "error", elapsed());
    byId("summary").textContent = cancelled
      ? "Stopped after " + elapsed() + " ms"
      : "Check input and limits, then retry.";
    status(
      cancelled ? "cancelled" : "error",
      cancelled
        ? "Cancelled"
        : error instanceof DOMException && error.name === "TimeoutError"
          ? "Timed out"
          : "Run failed",
    );
  } finally {
    if (active === control) active = undefined;
  }
}
byId("form").addEventListener("submit", (e) => {
  e.preventDefault();
  void run();
});
button("cancel").onclick = () => active?.abort();
button("clear").onclick = () => {
  ticket.value = "";
  reset();
  ticket.focus();
};
ticket.oninput = reset;
examples.forEach(
  (b) =>
    (b.onclick = () => {
      ticket.value = b.dataset.example!;
      reset();
      ticket.focus();
    }),
);
button("export").onclick = () => {
  if (active || !records.length) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([records.join("\n") + "\n"], { type: "application/x-ndjson" }),
  );
  a.download = "maple-trace.ndjson";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
window.addEventListener("pagehide", () => {
  ticket.value = "";
  reset();
});
void load();
