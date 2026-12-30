// Enterprise Workspace browser SDK. One session per client.
export const VERSION = "1.0.0";
export const labels = Object.freeze({
  draft: "Draft", pending: "Pending review", completed: "Completed",
  rejected: "Rejected", miss: "No match"
});
const agents = ["router", "researcher", "evaluator"];
const strings = (row, names) => names.every(name => typeof row[name] === "string");
const answer = row => strings(row, ["runId", "question", "draft", "source"]);
const validSteps = steps => Array.isArray(steps) && steps.length === agents.length &&
  steps.every((step, i) => step.agent === agents[i] && typeof step.detail === "string" &&
    typeof step.passed === "boolean" && Number.isSafeInteger(step.tokens) &&
    step.tokens >= 0 && step.tokens <= 8192);

function validate(state) {
  const { actor, tenant, role, items, tools, activity, archiveDays } = state;
  const author = role === "author";
  if (!["red", "blue"].includes(tenant) ||
      !(author ? ["alice", "bob"].includes(actor) : role === "reviewer" && actor === "robin") ||
      !Array.isArray(tools) || !tools.every(tool => typeof tool === "string") ||
      !Array.isArray(activity) || !activity.every(row =>
        strings(row, ["threadId", "runId"]) && agents.includes(row.agent)) ||
      (!author && (activity.length || tools.length)) ||
      !Number.isSafeInteger(archiveDays) || archiveDays < 0 ||
      !Array.isArray(items) || !items.every(row => answer(row) &&
        strings(row, ["threadId", "receipt"]) && Object.hasOwn(labels, row.status) &&
        Number.isSafeInteger(row.revision) && row.revision > 0 &&
        typeof row.archived === "boolean" && validSteps(row.steps) &&
        (row.history === undefined || (author && Array.isArray(row.history) &&
          row.history.length < 8 && row.history.every(answer))) &&
        (author || ["pending", "completed", "rejected"].includes(row.status)))) {
    throw new Error("Invalid workspace");
  }
  return [tenant, actor, role].join(".");
}

async function request(path, body, key, signal) {
  const headers = { "Content-Type": "application/json" };
  if (key) headers.Authorization = "Bearer " + key;
  const timeout = AbortSignal.timeout(["/work", "/work-stream"].includes(path) ? 60000 : 15000);
  const response = await fetch(path, {
    mode: "same-origin", credentials: "omit", redirect: "error", cache: "no-store",
    method: body ? "POST" : "GET", headers, body: JSON.stringify(body),
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout
  });
  if (!response.ok) throw response;
  if (path === "/work-stream") return response;
  return path === "/logout" ? null : response.json();
}

export async function loginMode() {
  const mode = await request("/mode");
  if (mode.enterprise !== true || typeof mode.sso !== "boolean") throw new Error("Invalid mode");
  return mode.sso;
}

export async function begin(account) {
  const binding = Array.from(crypto.getRandomValues(new Uint8Array(32)),
    n => n.toString(16).padStart(2, "0")).join("");
  const { url } = await request("/auth/begin", { account, binding });
  const target = new URL(url);
  if (target.protocol !== "https:" || target.hostname !== "127.0.0.1" ||
      target.username || target.password) throw new Error("Invalid provider");
  sessionStorage.setItem("workspaceLogin", JSON.stringify({ account, binding }));
  location.assign(target);
}

export async function finish(params, pending) {
  if (!pending || ["code", "state"].some(k => params.getAll(k).length !== 1 || !params.get(k)) ||
      params.has("error")) throw new Error("Invalid callback");
  const { account, binding } = JSON.parse(pending);
  const { key } = await request("/auth/finish", {
    account, binding, code: params.get("code"), state: params.get("state")
  });
  return key;
}

export class Workspace {
  #key;
  #identity;
  #session = new AbortController();

  constructor(key) {
    if (!key || typeof key !== "string") throw new Error("Missing key");
    this.#key = key;
  }

  async read(path = "/state", body = {}, signal) {
    if (!["/state", "/decision", "/work", "/archive"].includes(path)) throw new Error("Invalid path");
    const lifetime = this.#session.signal;
    lifetime.throwIfAborted();
    const state = await request(path, body, this.#key, signal ? AbortSignal.any([lifetime, signal]) : lifetime);
    lifetime.throwIfAborted();
    signal?.throwIfAborted();
    const identity = validate(state);
    if (this.#identity && identity !== this.#identity) throw new Error("Session changed");
    this.#identity = identity;
    return state;
  }

  async stream(body, onProgress, signal) {
    if (!body || typeof onProgress !== "function") throw new TypeError("Expected work and a progress callback");
    const lifetime = this.#session.signal;
    const active = signal ? AbortSignal.any([lifetime, signal]) : lifetime;
    active.throwIfAborted();
    const response = await request("/work-stream", body, this.#key, active);
    if (!response.body || response.headers.get("Content-Type")?.split(";")[0] !== "text/event-stream") {
      throw new Error("Invalid progress response");
    }
    const reader = response.body.pipeThrough(new TextDecoderStream("utf-8", {fatal:true})).getReader();
    let buffer = "", revision = 0, complete = false, size = 0;
    try {
      for (;;) {
        const part = await reader.read();
        active.throwIfAborted();
        if (part.done) break;
        size += part.value.length;
        if (size > 32768) throw new Error("Oversized progress response");
        buffer += part.value;
        let end;
        while ((end = buffer.indexOf("\n\n")) >= 0) {
          active.throwIfAborted();
          if (complete || !buffer.startsWith("data:")) throw new Error("Unexpected progress frame");
          const frame = JSON.parse(buffer.slice(5,end));
          buffer = buffer.slice(end + 2);
          if (frame.type === "error" && [400,403,409,423,429,503,504].includes(frame.status)) {
            throw new Response(null, {status:frame.status});
          }
          if (frame.type === "complete" && Object.keys(frame).length === 1) {
            complete = true;
            continue;
          }
          const {stage, kind, attempt} = frame;
          if (frame.type !== "progress" || Object.keys(frame).length !== 5 ||
              frame.revision !== revision + 1 || ![...agents,"workflow"].includes(stage) ||
              !["accepted","queued","claimed","completed","retry_scheduled","recovery_stopped",
                "failed","uncertain","succeeded","cancel","cancelled","resolve","transition"].includes(kind) ||
              !Number.isSafeInteger(attempt) || attempt < 0) throw new Error("Invalid progress event");
          revision++;
          onProgress({revision,stage,kind,attempt});
        }
      }
      if (!complete || buffer) throw new Error("Interrupted progress response");
    } finally {
      await reader.cancel().catch(() => {});
    }
    return this.read("/state", {}, active);
  }

  close(revoke) {
    this.#session.abort();
    const key = this.#key;
    this.#key = "";
    if (revoke) return request("/logout", {}, key);
  }
}

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

// A filtered table with a shared scale, exact values and keyboard-selectable evidence.
export function specialistResults(steps) {
  const section = document.createDocumentFragment();
  const form = document.createElement("form");
  const label = element("label", "Original answer checks");
  const filter = document.createElement("select");
  label.htmlFor = filter.id = "specialist";
  filter.add(new Option("All specialists", ""));
  steps.forEach(({ agent }) => filter.add(new Option(agent, agent)));
  form.append(label, filter);
  const table = document.createElement("table");
  const heading = table.createTHead().insertRow();
  heading.append(...["Agent", "Result", "Input tokens"].map(text => element("th", text)));
  const rows = table.createTBody();
  const note = element("p", "");
  note.setAttribute("role", "status");
  const total = steps.reduce((sum, step) => sum + step.tokens, 0);
  function render() {
    rows.replaceChildren();
    for (const step of steps) {
      if (filter.value && filter.value !== step.agent) continue;
      const row = rows.insertRow();
      const button = element("button", step.agent);
      button.onclick = () => {
        filter.value = step.agent;
        render();
        filter.focus();
      };
      row.insertCell().append(button);
      row.insertCell().textContent = step.passed ? "Passed" : "Failed";
      const bar = document.createElement("progress");
      bar.setAttribute("aria-hidden", "true");
      bar.max = total || 1;
      bar.value = step.tokens;
      row.insertCell().append(bar, String(step.tokens));
    }
    const selected = steps.find(step => step.agent === filter.value);
    note.textContent = (selected ? selected.detail + " " : "Select an agent to inspect its result. ") +
      "Run total · " + total + " lexical input tokens.";
  }
  filter.onchange = render;
  render();
  section.append(form, table, note);
  return section;
}
