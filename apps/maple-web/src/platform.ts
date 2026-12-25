import { observe, failure, forget } from "./observe.js";
import { assessSummary } from "./evaluate.js";
import { classifyTicket, connect, summarize, GatewayError, type Entry } from "./sdk.js";

const el = (id: string) => document.getElementById(id)!;
if (document.querySelector('meta[name="maple-gateway"][content="enabled"]')) {
  el("intro").textContent = "Run two agents in this browser or save a job for Core.";
  el("guide").hidden = true;
  el("connection").hidden = false;
  el("queue-panel").hidden = false;
} else {
  el("inference").hidden = false;
}
const token = el("token") as HTMLInputElement;
const values = el("values") as HTMLTextAreaElement;
const local = el("local");
const jobs = el("jobs");
const notice = el("notice");
type Client = Awaited<ReturnType<typeof connect>>;
let client: Client | undefined;
let busy = false;
let generation = 0;
function network() {
  el("network").textContent = navigator.onLine ? "Browser online" : "Browser offline";
}
window.addEventListener("online", network);
window.addEventListener("offline", network);
network();
function refresh() {
  const writable = client?.identity.role === "submitter";
  for (const button of document.querySelectorAll("button")) {
    if (button.closest("#observe")) continue;
    button.disabled =
      busy ||
      (button.id === "pair" && !!client) ||
      (button.id === "disconnect" && !client) ||
      (!writable && ["queue", "sync"].includes(button.id));
  }
  token.disabled = busy || !!client;
  values.disabled = busy;
}
function disconnect() {
  forget();
  generation++;
  client?.close();
  client = undefined;
  token.value = "";
  values.value = "";
  local.textContent = "Run locally to calculate a new result.";
  jobs.replaceChildren();
  el("identity").textContent = "Unpaired";
  notice.textContent = "Pair to open your queue.";
  busy = false;
  refresh();
}
window.addEventListener("pagehide", disconnect);
el("disconnect").onclick = disconnect;
function numbers() {
  const parts = values.value.split(",").map((v) => v.trim());
  if (
    parts.length > 256 ||
    !parts.every((v) => /^-?\d{1,7}$/.test(v) && Math.abs(Number(v)) <= 1000000)
  )
    throw new RangeError();
  return parts.map(Number);
}
function run(id: string, task: () => Promise<string>) {
  el(id).onclick = async () => {
    if (busy) return;
    const epoch = generation;
    busy = true;
    refresh();
    const target = id === "calculate" ? local : notice;
    target.textContent = "Working…";
    try {
      const message = await task();
      if (epoch === generation) target.textContent = message;
    } catch (error) {
      if (epoch !== generation) return;
      if (error instanceof GatewayError && error.status === 401) {
        disconnect();
        notice.textContent = "Session rejected or expired. Pair again.";
      } else
        target.textContent =
          error instanceof RangeError
            ? "Check the number list and try again."
            : "Action failed. Check your connection and permissions. Review the queue before retrying.";
    } finally {
      if (epoch === generation) {
        busy = false;
        refresh();
      }
    }
  };
}
function row(entry: Entry, session: Client) {
  const li = document.createElement("li");
  const { job, receipt } = entry;
  const label = document.createElement("span");
  label.textContent =
    job.kind + " · " + (receipt ? "Receipt " + receipt : "Pending · " + job.id);
  const info = document.createElement("span");
  info.textContent =
    job.kind === "summary"
      ? job.input.values.join(", ")
      : job.input.offers.length + " anonymous offers";
  li.append(label, info);
  function action(title: string, task: () => Promise<string>) {
    const button = document.createElement("button");
    button.className = "secondary";
    button.id = title + "-" + job.id;
    button.textContent = title;
    li.append(button);
    jobs.append(li);
    run(button.id, task);
  }
  if (receipt)
    action("Check", async () => {
      const { state, result } = await session.status(job.kind, receipt);
      const message = result ? state + " · " + JSON.stringify(result) : state;
      info.textContent = message;
      return message;
    });
  if (session.identity.role === "submitter")
    action("Forget", async () => {
      if (!confirm("Forget this local job and receipt? This cannot cancel work on Core."))
        return "Kept local copy.";
      await session.remove(job.id);
      await render(session);
      return "Local copy removed.";
    });
  jobs.append(li);
}
async function render(session: Client) {
  const entries = await session.list();
  if (client !== session) return;
  jobs.replaceChildren();
  for (const entry of entries) row(entry, session);
}
values.oninput = () => {
  local.textContent = "Run locally to update the result.";
};
run("calculate", async () => {
  const input = numbers();
  const finish = observe("summary");
  let result;
  try {
    result = await summarize(input);
  } catch (error) {
    finish(failure(error));
    throw error;
  }
  finish("ok", () => assessSummary(input, result));
  const { sum, min, max } = result;
  return "Sum " + sum + " · Minimum " + min + " · Maximum " + max;
});
run("pair", async () => {
  const epoch = generation;
  const secret = token.value;
  token.value = "";
  const session = await connect(secret);
  if (epoch !== generation) {
    session.close();
    return "";
  }
  client = session;
  const { tenant, principal, role } = session.identity;
  try {
    await render(session);
  } catch (error) {
    if (client === session) {
      client = undefined;
      session.close();
      jobs.replaceChildren();
    }
    throw error;
  }
  if (client === session)
    el("identity").textContent = tenant + " / " + principal + " · " + role;
  return "Paired. Review queued data before syncing.";
});
run("queue", async () => {
  const session = client!;
  await session.enqueue({
    kind: "summary",
    id: crypto.randomUUID(),
    input: { values: numbers() },
  });
  await render(session);
  return "Saved in this browser.";
});
run("sync", async () => {
  const session = client!;
  try {
    await session.sync();
  } finally {
    await render(session);
  }
  return "Sync complete. Check a receipt for the latest result.";
});
refresh();

const ticket = el("ticket") as HTMLInputElement;
const backend = el("backend") as HTMLSelectElement;
const prediction = el("prediction");
let inference: AbortController | undefined;
function invalidate() {
  inference?.abort();
  inference = undefined;
  prediction.textContent = "For review only. No automatic routing.";
}
ticket.oninput = backend.onchange = invalidate;
window.addEventListener("pagehide", () => {
  invalidate();
  ticket.value = "";
});
el("classify").onclick = async () => {
  invalidate();
  const engine = backend.value;
  if (engine !== "auto" && engine !== "webgpu" && engine !== "wasm") return;
  const controller = new AbortController();
  inference = controller;
  const finish = observe("classification");
  prediction.textContent = "Running locally…";
  try {
    const answer = await classifyTicket(ticket.value, {
      backend: engine,
      signal: controller.signal,
    });
    if (inference !== controller) return finish("cancelled");
    finish(answer.label === "uncertain" ? "review" : "ok", () => ({
      grade: "unscored",
      spans: [{ agent: answer.backend, grade: "unscored", durationMs: null }],
    }));
    const team =
      answer.label === "uncertain"
        ? "Uncertain. Review manually."
        : "Suggested team · " + answer.label;
    prediction.textContent =
      team +
      " · " +
      (answer.backend === "wasm" ? "WebAssembly" : "WebGPU") +
      " · " +
      answer.model;
  } catch (error) {
    finish(failure(error, controller.signal));
    if (inference === controller)
      prediction.textContent =
        error instanceof TypeError
          ? "Enter a short printable ticket."
          : "Local inference unavailable. Check the engine selection and try again.";
  } finally {
    if (inference === controller) inference = undefined;
  }
};
