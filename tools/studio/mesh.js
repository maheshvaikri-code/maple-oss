import { Continuity } from "/continuity.js";

const byId = id => document.getElementById(id);
const topics = ["delivery", "billing", "access"];
const status = byId("status");
let session, engine, fleet, busy = false;
const branches = new Map();

function theme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  byId("theme").textContent = dark ? "Light mode" : "Dark mode";
}
theme(matchMedia("(prefers-color-scheme: dark)").matches);
byId("theme").onclick = () => theme(!document.documentElement.classList.contains("dark"));

function reset() {
  session = engine = fleet = undefined;
  branches.clear();
  for (const id of ["topic", "order", "partner"]) byId(id).selectedIndex = 0;
  preview();
  for (const id of ["jobs", "identity", "steps", "details", "runs", "metrics", "peers", "release"]) {
    byId(id).replaceChildren();
  }
  byId("workspace").hidden = byId("logout").hidden = byId("refresh").hidden = true;
  byId("login").hidden = false;
  byId("code").focus();
}

class Notice extends Error {}

async function post(path, body = {}) {
  const headers = { "Content-Type": "application/json" };
  if (session) headers.Authorization = "Bearer " + session.token;
  const response = await fetch("/api/" + path, {
    method: "POST", headers, body: JSON.stringify(body), mode: "same-origin",
    referrerPolicy: "same-origin", credentials: "omit", redirect: "error", signal: AbortSignal.timeout(15000),
  }).catch(() => {
    throw new Notice("Network unavailable. Check the connection and refresh before retrying.");
  });
  if (response.status === 401) {
    reset();
    throw new Notice("Sign in with a fresh one-time code.");
  }
  if (response.status === 429) throw new Notice("Request limit reached. Wait a minute and refresh.");
  if (response.status === 409 && path === "submit") {
    throw new Notice("Handoff not accepted. Check that a peer is registered for this topic, then retry sync.");
  }
  if (response.status === 409) throw new Notice("Network state changed. Refresh before retrying.");
  if (!response.ok) throw new Notice(path === "submit"
    ? "Handoff unconfirmed. Check for a registered peer and retry sync."
    : "Request failed. Check your role and refresh before retrying.");
  return response.json();
}

async function perform(action) {
  if (busy) return;
  busy = true;
  byId("runs").disabled = true;
  document.querySelector("main").setAttribute("aria-busy", "true");
  status.className = "";
  status.textContent = "Working…";
  try {
    status.textContent = await action();
  } catch (error) {
    status.className = "error";
    status.textContent = error instanceof Notice ? error.message :
      "Could not verify this operation. Refresh and check the saved state.";
    status.scrollIntoView({ block: "nearest" });
  } finally {
    busy = false;
    byId("runs").disabled = false;
    if (engine && byId("details").classList.contains("warn") && document.activeElement === document.body) {
      byId("runs").focus();
    }
    document.querySelector("main").removeAttribute("aria-busy");
  }
}

function bind(id, action) {
  byId(id).onclick = () => perform(action);
}

// The editor has a fixed vocabulary. Stored graphs never supply executable code.
function graph() {
  return {
    maxSteps: 3, name: "desk", maxTokens: 64, timeoutMs: 5000, output: "handoff",
    nodes: [
      { id: "route", capability: "route", after: [] },
      { id: "policy", capability: "policy", after: byId("order").value === "serial" ? ["route"] : [] },
      { id: "handoff", capability: "handoff", after: ["route", "policy"] },
    ],
  };
}

function preview() {
  const serial = graph().nodes[1].after.length > 0;
  byId("graph").classList.toggle("serial", serial);
  byId("source").textContent = byId("topic").value;
  byId("flow").textContent = serial
    ? "Policy waits for routing. Handoff follows both checks."
    : "Route and policy run together. Handoff waits for both checks.";
}
byId("topic").onchange = byId("order").onchange = preview;
byId("partner").append(...topics.map(topic => new Option(topic, topic)));
preview();

function localEngine(scope) {
  const skills = new Map([
    ["route", async ({input}) => ({ text: input, tokens: 1 })],
    ["policy", async ({input}) => {
      if (!topics.includes(input)) throw new Error("Unsupported topic");
      return { text: "allowed", tokens: 1 };
    }],
    ["handoff", async ({input, results}) => {
      if (results.route !== input || results.policy !== "allowed") throw new Error("Checks missing");
      return { text: input, tokens: 1 };
    }],
  ]);
  return new Continuity(scope, skills);
}

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

async function saved(selected = byId("runs").value) {
  const runs = await engine.list();
  byId("empty").hidden = !!runs.length;
  byId("saved").hidden = !runs.length;
  const run = runs.find(item => item.key === selected) ?? runs[0];
  byId("runs").replaceChildren(...runs.map(item =>
    new Option(`${item.input} · ${item.key.slice(0, 8)} · ${item.status}`, item.key)));
  if (!run) return;
  byId("runs").value = run.key;
  const order = run.graph.nodes[1].after.length ? "Route first" : "Parallel";
  const link = run.remote ? " · Job " + run.remote.slice(0, 8) : "";
  const held = ["held", "running"].includes(run.status);
  byId("details").textContent = `${order} · ${run.status}${link}` +
    (held ? " · Inspect before continuing. Automatic retry is blocked." : "");
  byId("details").className = held ? "warn" : "";
  byId("steps").replaceChildren(...run.graph.nodes.map(({id}) => {
    const frame = run.frames.find(item => item.id === id);
    return element("li", id + " · " + (frame ? frame.text : "pending"), frame ? "good" : "");
  }));
  byId("advance").hidden = run.status !== "ready";
  byId("sync").hidden = run.status !== "complete";
}

byId("runs").onchange = () => perform(async () => {
  await saved();
  return "Showing saved browser run.";
});
bind("create", async () => {
  const run = await engine.create(crypto.randomUUID(), graph(), byId("topic").value);
  await saved(run.key);
  byId("advance").focus();
  return "Run saved in this browser.";
});
bind("advance", async () => {
  const run = await engine.advance(byId("runs").value);
  await saved(run.key);
  if (run.status === "complete") byId("sync").focus();
  return "Browser run · " + run.status;
});
bind("sync", async () => {
  const key = byId("runs").value;
  await engine.sync(key, async (key, input, output) => {
    if (input !== output || !topics.includes(output)) throw new Error("Invalid handoff");
    const job = await post("submit", {key, topic: output});
    if (job.key !== key || job.actor !== session.actor || job.topic !== input || !job.id) {
      throw new Error("Handoff mismatch");
    }
    return job.id;
  });
  await saved(key);
  document.querySelector("#network h2").focus();
  return refresh();
});

function jobRow(job) {
  const row = document.createElement("article");
  const heading = element("div", "", "row");
  const tone = ["denied", "held"].includes(job.state) ? "error" :
    job.state === "completed" ? "good" : "warn";
  heading.append(element("h3", `${job.topic} · ${job.actor} → ${job.peer}`),
    element("strong", job.state, tone));
  row.append(heading, element("p", `Release ${job.release} · Revision ${job.revision} · Job ${job.id.slice(0, 8)}` +
    (job.parent ? " · Branch of " + job.parent.slice(0, 8) : "")));
  if (job.frames?.length) {
    const replay = document.createElement("details");
    replay.open = job.state === "review" && session.role === "reviewer";
    replay.append(element("summary", `Replay · ${job.frames.length} ${job.frames.length === 1 ? "frame" : "frames"}`));
    const frames = document.createElement("ol");
    for (const frame of job.frames) frames.append(element("li", `${frame.route} · ${frame.tokens} tokens · ${frame.text}`));
    replay.append(frames);
    row.append(replay);
  } else if (job.state === "review") {
    row.append(element("p", "Output withheld until approval."));
  }

  const actions = element("div", "", "row");
  const ref = { id: job.id, revision: job.revision };
  function action(label, path, body, style = "primary") {
    const button = element("button", label, style);
    button.onclick = () => perform(async () => {
      await post(path, body);
      if (path === "branch") {
        branches.delete(job.id);
        button.disabled = true;
      }
      const message = await refresh();
      document.querySelector("#network h2").focus();
      return message;
    });
    actions.append(button);
  }
  if (session.role === "peer" && session.actor === job.peer && job.state === "offered") {
    row.append(element("p", "Accepting authorizes one simulated MCP handbook lookup for " + job.topic + "."));
    action("Accept and authorize lookup", "accept", {...ref, topic: job.topic});
  }
  if (session.role === "operator" && job.state === "accepted" && !fleet.paused) {
    action("Run one tick", "tick", ref);
  }
  if (session.role === "reviewer" && job.state === "review") {
    if (job.frames?.length) action("Approve output", "decide", {...ref, approved: true});
    action("Deny output", "decide", {...ref, approved: false}, "error");
  }
  if (session.role === "runner" && session.actor === job.actor) {
    if (job.state === "offered" && fleet.peers.some(peer =>
      peer.topic === job.topic && peer.actor !== job.peer && peer.actor !== job.actor)) {
      action("Reassign", "reassign", ref);
    }
    if (job.state === "completed") {
      if (!branches.has(job.id)) branches.set(job.id, crypto.randomUUID());
      action("Branch job", "branch", {id: job.id, key: branches.get(job.id)}, "");
    }
  }
  row.append(actions);
  return row;
}

async function refresh() {
  const snapshot = await post("snapshot");
  const {peers, jobs, release, paused, metrics} = snapshot;
  if (!Array.isArray(peers) || !Array.isArray(jobs) || ![1, 2].includes(release) || !metrics) {
    throw new Error("Invalid snapshot");
  }
  fleet = snapshot;
  byId("release").textContent = "Release " + release + (paused ? " · Paused" : " · Manual ticks");
  byId("peers").textContent = peers.length
    ? "Registered peers · " + peers.map(peer => peer.actor + " / " + peer.topic + " / " + peer.domain).join(", ")
    : "No registered peers. Sign in as a peer in a separate browser to register.";
  byId("switch").textContent = release === 1 ? "Use release 2" : "Roll back to release 1";
  byId("pause").textContent = paused ? "Resume ticks" : "Pause ticks";
  byId("metrics").textContent = `${metrics.completed} completed · ${metrics.passed} passed · ${metrics.failed} failed · ${metrics.tokens} tokens`;
  byId("jobs").replaceChildren(...jobs.slice().reverse().map(jobRow));
  if (!jobs.length) byId("jobs").append(element("p", "No handoffs yet."));
  byId("operator").hidden = session.role !== "operator";
  return "Last refreshed at " + new Date().toLocaleTimeString() + ". Refresh to see changes.";
}

bind("refresh", async () => {
  if (engine) await saved();
  return refresh();
});
bind("register", async () => {
  await post("register", {topic: byId("partner").value});
  return refresh();
});
async function configure(release, paused) {
  await post("configure", {revision: fleet.revision, release, paused});
  return refresh();
}
bind("switch", () => configure(3 - fleet.release, fleet.paused));
bind("pause", () => configure(fleet.release, !fleet.paused));
bind("export", async () => {
  const result = await post("events");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(result)], {type: "application/json"}));
  link.download = "observe.json";
  link.click();
  URL.revokeObjectURL(link.href);
  return `Exported ${result.events.length} Observe events.`;
});

byId("login").onsubmit = event => {
  event.preventDefault();
  void perform(async () => {
    const code = byId("code").value.trim();
    byId("code").value = "";
    const grant = await post("exchange", {code});
    if (!grant.token || !grant.scope || !["runner","operator","peer","reviewer"].includes(grant.role)) {
      throw new Notice("Invalid session. Request a fresh code.");
    }
    session = grant;
    byId("identity").textContent = [grant.tenant, grant.actor, grant.role].join(" · ");
    byId("login").hidden = true;
    byId("refresh").hidden = byId("workspace").hidden = byId("logout").hidden = false;
    for (const id of ["peer","operator","runner"]) byId(id).hidden = true;
    document.querySelector("h1").focus();
    if (grant.role === "runner") {
      engine = localEngine(grant.scope);
      byId("runner").hidden = false;
      await saved();
    }
    byId("peer").hidden = grant.role !== "peer";
    return refresh();
  });
};
bind("logout", async () => {
  try {
    await post("logout");
  } finally {
    reset();
  }
  return "Signed out. Use a new code to resume.";
});
