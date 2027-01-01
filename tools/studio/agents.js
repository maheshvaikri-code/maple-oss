const el = (id) => document.getElementById(id);
const node = (tag, text) => {
  const item = document.createElement(tag);
  item.textContent = text;
  return item;
};
const states = {
  queued: "Queued",
  running: "Running",
  review: "Needs review",
  completed: "Approved",
  denied: "Denied",
  failed: "Failed",
  held: "Held",
};
let session, selected, pending;
let runs = [];
let busy = false;
let stale = false;

function theme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  el("theme").textContent = dark ? "Light mode" : "Dark mode";
}
theme(matchMedia("(prefers-color-scheme: dark)").matches);
el("theme").onclick = () => theme(!document.documentElement.classList.contains("dark"));

function controls() {
  el("retry").hidden = !pending;
  for (const control of document.querySelectorAll("button:not(#theme), input, select")) {
    const needsFreshState = control.closest("#actions, #new, #playground");
    control.disabled = busy || Boolean(needsFreshState && (stale || pending));
  }
}

function reset() {
  session = selected = pending = undefined;
  runs = [];
  stale = false;
  for (const id of ["workspace", "refresh", "logout", "new", "playground"]) el(id).hidden = true;
  el("playground").reset();
  clearPreview();
  for (const id of [
    "tenant",
    "runs",
    "title",
    "summary",
    "facts",
    "frames",
    "next",
    "actions",
    "decision",
  ])
    el(id).replaceChildren();
  document.querySelector("dialog").onclose = null;
  el("login").hidden = false;
  el("new").reset();
  el("login").reset();
}

function fact(name, value, list = el("facts")) {
  const group = node("div", "");
  group.append(node("dt", name), node("dd", value));
  list.append(group);
}

const plans = {
  researcher: ["Retrieve sample", "Summarize"],
  planner: ["Retrieve sample", "Plan", "Validate plan"],
  critic: ["Retrieve sample", "Check requirement", "Revise"],
};
const stages = {
  "Retrieve sample": "Find the matching passage in the synthetic handbook.",
  Summarize: "Use the offline model to restate the selected evidence.",
  Plan: "Draft two steps from the requirement without taking action.",
  "Validate plan": "Check both numbered steps and the original requirement.",
  "Check requirement": "Compare the passage with the expected rule for this example.",
  Revise: "Combine the draft and review note in a single model turn.",
};

function displayPlan(completed = false) {
  const plan = el("plan");
  plan.replaceChildren();
  plans[el("pattern").value].forEach((name, index) => {
    const button = node("button", name);
    button.type = "button";
    button.dataset.step = String(index + 1);
    button.setAttribute("aria-pressed", "false");
    button.onclick = () => {
      for (const item of plan.children)
        item.setAttribute("aria-pressed", String(item === button));
      el("stage-detail").textContent = (completed ? "Completed · " : "Planned · ") + stages[name];
    };
    plan.append(button);
  });
  plan.firstElementChild.onclick();
}

function clearPreview() {
  displayPlan();
  el("preview-result").hidden = true;
  el("preview-result").replaceChildren();
}

function renderPreview({ output, source, tokens, steps, trace }) {
  const text = (value) => typeof value === "string" && value.trim().length > 0;
  if (!text(output) || !text(source) || !count(tokens) || !count(steps) ||
      tokens < 1 || steps < 1 || !Array.isArray(trace) || trace.length < 1 ||
      trace.length > 8 || !trace.every(text)) throw new Error("Invalid preview");
  const expected = plans[el("pattern").value];
  const topic = el("preview-goal").value.split(" ")[1];
  if (source !== "sample-" + topic + "#1" || trace.length !== expected.length ||
      trace.some((stage, i) => stage !== expected[i])) throw new Error("Unexpected trace");
  displayPlan(true);
  const facts = node("dl", "");
  fact("Source", source, facts);
  fact("Synthetic tokens", tokens, facts);
  fact("Model steps", steps, facts);
  const events = node("ol", "");
  for (const event of trace) events.append(node("li", event));
  const panel = el("preview-result");
  panel.replaceChildren(node("h3", "Preview output"), node("pre", output), facts,
    node("strong", "Trace"), events);
  panel.hidden = false;
}

function action(name, fn, style = "primary") {
  const button = node("button", name);
  button.className = style;
  button.onclick = fn;
  el("actions").append(button);
}

function decide(run, approved) {
  const dialog = document.querySelector("dialog");
  el("decision").textContent = (approved ? "Approve " : "Deny ") + run.goal + "?";
  el("confirm").textContent = approved ? "Confirm approval" : "Confirm denial";
  el("confirm").className = approved ? "primary" : "danger";
  dialog.returnValue = "";
  dialog.onclose = () => {
    if (dialog.returnValue === "confirm")
      request("decide", { id: run.id, revision: run.revision, approved });
  };
  dialog.showModal();
}

function renderRun(run) {
  const { id, revision, actor, status, frames, team } = run;
  const owner = session.role === "runner" && actor === session.actor;
  el("title").textContent = run.goal;
  el("summary").textContent = "Run " + id + " · Revision " + revision;
  el("facts").replaceChildren();
  fact("Status", states[status]);
  el("facts").lastChild.lastChild.dataset.state = status;
  fact("Runner", actor);
  fact("Steps recorded", frames.length + " of " + team.length);
  fact(
    ["running", "held"].includes(status) ? "Tokens incl. reserve" : "Tokens spent",
    run.spent + " of " + run.budget,
  );
  if (run.reviewer) fact("Reviewer", run.reviewer);
  if (run.parent) fact("Branched from", run.parent);
  el("frames").replaceChildren();
  team.forEach((specialist, index) => {
    const frame = frames[index];
    const row = node("li", "");
    row.append(node("strong", specialist));
    if (frame) {
      row.append(
        node(
          "small",
          [
            "Route " + frame.route,
            frame.tokens + " tokens",
            "Attempts " + frame.attempts,
            "Context entries dropped " + frame.dropped,
          ].join(" · "),
        ),
        node("pre", frame.text),
      );
    } else {
      row.append(node("small", "No output recorded"));
    }
    el("frames").append(row);
  });
  el("actions").replaceChildren();
  el("next").textContent = {
    queued: owner
      ? "Run one specialist at a time. Each step reserves " + run.reserve + " tokens."
      : "Waiting for the runner to start the next step.",
    running: "A step was claimed. Refresh to check for an outcome. Do not repeat it.",
    held: "Outcome unknown. The reservation remains in place. Check with the operator.",
    failed: "The run stopped before completion. Check the token budget.",
    review: "A separate reviewer must approve or deny these results.",
    completed: owner
      ? "A branch starts fresh and requires its own review."
      : "The reviewer approved these results.",
    denied: "The reviewer denied these results. This run is closed.",
  }[status];
  if (owner && status === "queued")
    action("Run " + team[frames.length], () => request("step", { id, revision }));
  if (owner && status === "completed")
    action("Branch run", () => request("branch", { id, key: crypto.randomUUID() }));
  if (status === "review" && session.role === "reviewer" && actor !== session.actor) {
    action("Approve", () => decide(run, true));
    action("Deny", () => decide(run, false), "danger");
  }
}

function render() {
  const current = runs.find((run) => run.id === selected) ?? runs[0];
  selected = current?.id;
  el("runs").replaceChildren();
  for (const run of runs) {
    const button = node("button", run.goal);
    const meta = node("small", "");
    const state = node("span", states[run.status]);
    state.dataset.state = run.status;
    meta.append(node("code", run.id.slice(0, 8)), state);
    button.append(meta);
    if (run.id === selected) button.setAttribute("aria-current", "true");
    button.onclick = () => {
      selected = run.id;
      render();
      controls();
      el("title").focus();
    };
    el("runs").append(button);
  }
  el("detail").hidden = !current;
  if (current) return renderRun(current);
  el("title").textContent = "No runs yet";
  el("summary").textContent =
    session.role === "runner"
      ? "Choose a goal and queue your first run."
      : "Refresh after a runner queues a goal.";
}

async function post(route, payload) {
  const headers = { "Content-Type": "application/json" };
  if (session) headers.Authorization = "Bearer " + session.token;
  const response = await fetch("/api/" + route, {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(15000),
    mode: "same-origin",
    referrerPolicy: "same-origin",
    credentials: "omit",
    redirect: "error",
  });
  if (!response.ok) throw Object.assign(new Error("Request rejected"), { status: response.status });
  return response.json();
}

const label = (value) => typeof value === "string" && /^[a-zA-Z0-9_-]{1,64}$/.test(value);
const count = (value) => Number.isSafeInteger(value) && value >= 0;

function valid(run) {
  return (
    run &&
    typeof run.id === "string" &&
    /^[a-f0-9]{32}$/.test(run.id) &&
    label(run.actor) &&
    (run.reviewer === null || label(run.reviewer)) &&
    typeof run.goal === "string" &&
    count(run.revision) &&
    count(run.budget) &&
    count(run.reserve) &&
    count(run.spent) &&
    typeof run.status === "string" &&
    Object.hasOwn(states, run.status) &&
    Array.isArray(run.team) &&
    run.team.length > 0 &&
    run.team.length <= 8 &&
    run.team.every(label) &&
    Array.isArray(run.frames) &&
    run.frames.length <= run.team.length &&
    (run.status !== "queued" || run.frames.length < run.team.length) &&
    run.frames.every(
      (frame) =>
        typeof frame?.text === "string" &&
        frame.text.length <= 4096 &&
        label(frame.route) &&
        count(frame.tokens) &&
        count(frame.attempts) &&
        count(frame.dropped),
    )
  );
}

function announce(text, error = false) {
  el("status").textContent = text;
  el("status").classList.toggle("error", error);
}

// No automatic replay after transport loss. Only keyed requests can be retried.
async function request(route, payload = {}) {
  if (busy) return;
  busy = true;
  controls();
  let focus = "title";
  const step = runs.find((run) => run.id === selected);
  announce(
    {
      exchange: "Signing in…",
      list: "Refreshing runs…",
      preview: "Running preview…",
      submit: "Queuing run…",
      step: "Running " + step?.team[step.frames.length] + "…",
      decide: "Saving decision…",
      branch: "Queuing branch…",
      logout: "Signing out…",
    }[route],
  );
  try {
    if (route === "exchange") {
      const auth = await post(route, payload);
      if (
        typeof auth?.token !== "string" ||
        !auth.token ||
        !label(auth.actor) ||
        !label(auth.tenant) ||
        !["runner", "reviewer"].includes(auth.role)
      )
        throw new Error("Invalid session");
      session = auth;
      el("tenant").textContent = [auth.tenant, auth.actor, auth.role].join(" · ");
      el("login").hidden = true;
      el("new").hidden = auth.role !== "runner";
      for (const id of ["refresh", "logout"]) el(id).hidden = false;
      focus = auth.role === "runner" ? "goal" : "title";
      route = "list";
      payload = {};
      announce("Loading runs…");
    }
    const result = await post(route, payload);
    if (route === "preview") {
      renderPreview(result);
      focus = "preview";
      announce("Preview complete.");
      return;
    }
    if (route === "logout") {
      reset();
      focus = "code";
      announce("Signed out.");
      return;
    }
    if (route === "list") {
      if (!Array.isArray(result?.runs) || result.runs.length > 50 || !result.runs.every(valid))
        throw new Error("Invalid list");
      runs = result.runs;
      stale = false;
      announce(pending ? "Request unconfirmed. Retry with the original key." : "Runs updated.");
    } else {
      if (!valid(result)) throw new Error("Invalid run");
      pending = undefined;
      selected = result.id;
      runs = runs.some((run) => run.id === selected)
        ? runs.map((run) => (run.id === selected ? result : run))
        : [result, ...runs].slice(0, 50);
      announce(
        {
          submit: "Run queued.",
          branch: "Branch queued.",
          step: states[result.status] + ".",
          decide: payload.approved ? "Run approved." : "Run denied.",
        }[route],
      );
    }
    el("workspace").hidden = false;
    el("playground").hidden = session.role !== "runner";
    render();
  } catch (error) {
    if (!session || error.status === 401 || route === "logout") {
      reset();
      focus = "code";
      announce(
        route === "exchange"
          ? "Sign-in failed. Use a fresh one-time code."
          : route === "logout"
            ? "Local session cleared. Server sign-out unconfirmed."
            : "Session ended. Sign in with a new code.",
        true,
      );
    } else if (route === "preview") {
      focus = "preview";
      announce(error.status === 429
        ? "Preview limit reached. Wait one minute and try again."
        : "Preview failed. Try Run preview again.", true);
    } else if (
      payload.key &&
      (!error.status || error.status >= 500 || (pending && error.status === 429))
    ) {
      pending = { route, payload };
      focus = "retry";
      announce(
        error.status === 429
          ? "Request unconfirmed. Wait one minute before retrying."
          : "Request unconfirmed. Retry with the original key.",
        true,
      );
    } else {
      stale = true;
      focus = "refresh";
      if (payload.key) pending = undefined;
      announce(
        error.status === 429
          ? "Request limit reached. Wait one minute and refresh."
          : route === "list"
            ? "Refresh failed. The view may be stale. Try Refresh again."
            : error.status === 409
              ? "This view is stale. Refresh before continuing."
              : "Action unconfirmed. Refresh to check the run before continuing.",
        true,
      );
    }
  } finally {
    busy = false;
    controls();
    el(focus).focus();
  }
}

el("login").onsubmit = (event) => {
  event.preventDefault();
  const code = el("code").value.trim();
  el("code").value = "";
  request("exchange", { code });
};
el("new").onsubmit = (event) => {
  event.preventDefault();
  if (!stale && !pending) request("submit", { goal: el("goal").value, key: crypto.randomUUID() });
};
for (const option of el("goal").options) el("preview-goal").append(option.cloneNode(true));
displayPlan();
el("playground").onchange = () => {
  clearPreview();
  if (!busy && !pending && !stale) announce("Ready to preview.");
};
el("playground").onsubmit = (event) => {
  event.preventDefault();
  if (busy || stale || pending || session?.role !== "runner") return;
  clearPreview();
  request("preview", { goal: el("preview-goal").value, pattern: el("pattern").value });
};
el("refresh").onclick = () => request("list");
el("retry").onclick = () => request(pending.route, pending.payload);
el("logout").onclick = () => request("logout");
