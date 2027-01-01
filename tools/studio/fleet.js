import { signIn } from "/fleet-sdk.js";

const el = (id) => document.getElementById(id);
const show = (id, visible) => {
  el(id).hidden = !visible;
};
const node = (tag, text) => {
  const item = document.createElement(tag);
  item.textContent = text;
  // Refresh can replace the run and worker buttons during a pending detail read.
  if (tag === "button") item.disabled = busy;
  return item;
};
let client, snapshot, selected, pending;
let busy = false;
const label = (status) =>
  ({
    interrupted: "Awaiting review",
    pending: "Outcome unknown",
    running: "Running",
    completed: "Completed",
    queued: "Queued",
    failed: "Failed",
  })[status];

function setTheme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  el("theme").textContent = dark ? "Light mode" : "Dark mode";
}
setTheme(matchMedia("(prefers-color-scheme: dark)").matches);
el("theme").onclick = () =>
  setTheme(!document.documentElement.classList.contains("dark"));
el("newtopic").replaceChildren(
  ...Array.from(el("topic").options, (o) => o.cloneNode(true)),
);

function reset() {
  client = snapshot = selected = pending = undefined;
  show("empty", true);
  show("retry", false);
  for (const id of [
    "logout",
    "refresh",
    "workspace",
    "detail",
    "new",
    "admin",
    "pool",
    "review",
    "fork",
  ])
    show(id, false);
  for (const id of [
    "tenant",
    "metrics",
    "runs",
    "facts",
    "audit",
    "workers",
    "frames",
    "workflow",
    "question",
    "estimate",
    "origin",
    "hint",
  ])
    el(id).replaceChildren();
  for (const form of document.forms) form.reset();
  show("login", true);
  el("assertion").focus();
}

function announce(text, error = false) {
  el("status").textContent = text;
  el("status").classList.toggle("error", error);
}

function setBusyControls(disabled) {
  for (const control of document.querySelectorAll("button:not(#theme), input, select"))
    control.disabled = disabled;
}

// Serialize actions so a delayed snapshot cannot replace a newer selection.
async function act(task, message = "Loading…") {
  if (busy) return;
  busy = true;
  const source = document.activeElement;
  announce(message);
  setBusyControls(true);
  try {
    await task();
  } catch (error) {
    let reason = {
      400: "Check the inputs and try again.",
      403: "Action denied. Check your role and workflow budget, then refresh.",
      404: "Run unavailable. Refresh the history.",
      409: "The checkpoint or request changed, or a limit was reached. Refresh before continuing.",
      429: "Too many requests. Wait one minute and refresh.",
    }[error.status];
    if (!client)
      reason = "Sign-in failed. Use a fresh code from the lab terminal.";
    else if (error.status === 401) {
      reset();
      reason = "Session ended. Sign in with a new lab code.";
    }
    announce(
      reason ||
        (pending
          ? "Outcome unknown. Refresh the history before retrying the same action."
          : "Could not load current data. Refresh to try again."),
      true,
    );
  } finally {
    busy = false;
    setBusyControls(false);
    syncEdit();
    if (document.activeElement === document.body) {
      if (source.isConnected && source.getClientRects().length)
        source.focus({ preventScroll: true });
      else if (!client) el("assertion").focus();
      else el("status").focus();
    }
  }
}

function estimate() {
  const skill = snapshot.skills.find((s) => s.name === el("workflow").value);
  el("estimate").textContent = skill
    ? "Revision " +
      skill.revision +
      " · Budget of " +
      skill.budget +
      " estimated tokens per run"
    : "Workflow unavailable.";
}
el("workflow").onchange = estimate;

function render(data) {
  const first = !snapshot;
  snapshot = data;
  const { tenant, actor, role, metrics, context } = data;
  el("tenant").textContent = tenant + " / " + actor + " · " + role;
  show("workspace", true);
  show("new", role === "runner");
  show("admin", role === "operator");
  show("pool", role === "operator");
  el("workers").replaceChildren(...data.workers.map(w => {
    const row = node("div", "");
    row.className = "row";
    const info = node("div", "");
    info.className = "grow";
    const status = w.paused ? "Paused" : "Accepting work";
    const heading = node("strong", w.worker + " · " + status);
    info.append(heading, node("small", (w.stale ? "Stale heartbeat" : "Last heartbeat") +
      " · " + new Date(w.heartbeat).toLocaleTimeString()));
    const change = node("button", w.paused ? "Resume" : "Pause");
    change.setAttribute("aria-label", change.textContent + " " + w.worker);
    change.onclick = () => act(async () => {
      await client.dispatch(w.worker, !w.paused, w.revision);
      await refresh(w.worker + (w.paused ? " resumed." : " paused."));
    });
    row.append(info, change);
    return row;
  }));
  if (!data.workers.length) el("workers").textContent = "No worker has reported yet.";
  if (role === "runner") {
    const previous = el("workflow").value;
    el("workflow").replaceChildren(
      ...data.skills.map((s) => new Option(s.name, s.name)),
    );
    if (data.skills.some((s) => s.name === previous))
      el("workflow").value = previous;
    if (first && context.topic) {
      el("topic").value = context.topic;
      el("units").value = context.units;
    }
    estimate();
  }
  el("metrics").replaceChildren(
    ...Object.entries({
      completed: metrics.completed,
      failed: metrics.failed,
      "checks passed": metrics.passed,
      "estimated tokens": metrics.tokens,
    }).map(([name, value]) => {
      const item = node("span", "");
      item.append(node("strong", value.toLocaleString()), name);
      return item;
    }),
  );
  el("runs").replaceChildren(
    ...data.runs.map((run) => {
      const button = node("button", "");
      button.dataset.id = run.id;
      button.setAttribute("aria-pressed", run.id === selected?.id);
      const state = node("span", label(run.status));
      state.dataset.state = run.status;
      button.append(
        node("span", run.workflow + (run.parent ? " · Branch" : "")),
        state,
        node(
          "small",
          run.id.slice(0, 8) +
            " · " +
            run.actor +
            " · " +
            (run.worker || "No worker yet"),
        ),
      );
      button.onclick = () =>
        act(async () => {
          await inspect(run.id);
          announce("Run opened.");
          el("detail").focus();
        });
      return button;
    }),
  );
  el("hint").textContent = data.runs.length
    ? "Select a run to inspect its checkpoints."
    : "No runs yet. " +
      (role === "runner"
        ? "Queue a workflow above to get started."
        : "Refresh after a runner queues a workflow.");
  el("audit").replaceChildren(
    ...data.audit.map((event) => {
      const row = node("div", "");
      for (const value of [
        new Date(event.at).toLocaleString(),
        event.actor,
        [event.action, event.target, event.revision === null ? null : "v"+event.revision].filter(Boolean).join(" · "),
        event.outcome,
      ])
        row.append(node("span", value));
      return row;
    }),
  );
}

async function refresh(message = "History updated.") {
  let data;
  try {
    data = await client.snapshot();
  } catch (error) {
    if (error.status === 403) error.status = 401;
    throw error;
  }
  render(data);
  if (selected) await inspect(selected.id);
  announce(message + " " + new Date().toLocaleTimeString());
}
el("refresh").onclick = () => act(() => refresh(), "Refreshing…");

function summary(run) {
  const state = run.frames.at(-1)?.state;
  const verdict =
    typeof state?.approved === "boolean"
      ? state.approved
        ? "Approved"
        : "Denied"
      : "No decision";
  return [
    run.workflow,
    label(run.status),
    verdict,
    run.tokens + " estimated tokens",
  ].join(" · ");
}
function syncEdit() {
  const allowed = selected?.branchable.includes(Number(el("origin").value));
  el("edit").disabled = !allowed;
  const editing = allowed && el("edit").checked;
  show("changes", editing);
  el("newunits").disabled = !editing;
}
el("origin").onchange = el("edit").onchange = syncEdit;

async function inspect(id) {
  const run = await client.get(id);
  const parent = run.parent ? await client.get(run.parent) : null;
  const previous = selected?.id === id;
  const origin = el("origin").value;
  selected = run;
  for (const button of el("runs").children)
    button.setAttribute("aria-pressed", button.dataset.id === id);
  show("detail", true);
  show("empty", false);
  const facts = el("facts");
  facts.replaceChildren(
    node("h2", run.workflow + " · " + label(run.status)),
    node("code", id),
    node(
      "p",
      "Submitted by " +
        run.actor +
        " · " +
        (run.worker || "No worker yet") +
        " · " +
        run.tokens +
        " estimated tokens",
    ),
  );
  if (parent) {
    facts.append(
      node("h3", "Compare with parent"),
      node("p", "Parent " + parent.id.slice(0, 8) + " · " + summary(parent)),
      node("p", "Branch " + id.slice(0, 8) + " · " + summary(run)),
    );
  }
  if (run.digest) facts.append(node("code", "Digest " + run.digest));
  const frame = run.frames.at(-1);
  if (frame) {
    const state = frame.state;
    const prior = parent?.frames.at(-1)?.state;
    const info = node("dl", "");
    for (const [field, title] of Object.entries({
      topic:"Topic", units:"Units", team:"Team", article:"Policy",
      priority:"Priority", outcome:"Outcome",
    })) {
      if (!Object.hasOwn(state,field)) continue;
      const value = String(state[field]);
      const changed = prior && Object.hasOwn(prior,field) && prior[field] !== state[field];
      const description = node("dd", changed ? prior[field]+" → "+value : value);
      if (changed) description.className = "changed";
      info.append(node("dt",title), description);
    }
    if (run.decision)
      info.append(node("dt","Review"),node("dd",(run.decision.approved ? "Approved" : "Denied")+" by "+run.decision.actor));
    if (state.score !== undefined)
      info.append(node("dt","Evaluation"),node("dd",state.score===10000 ? "Passed" : "Failed"));
    facts.append(info);
    if (state.guide) facts.append(node("p",state.guide));
    const raw = node("details", "");
    raw.append(node("summary","Inspect state and tool receipts"),node("pre",JSON.stringify(state,null,2)));
    facts.append(raw);
  }
  if (run.status === "pending")
    facts.append(
      node(
        "p",
        "The worker could not confirm the outcome. Check with an operator before starting another run.",
      ),
    );
  show(
    "review",
    snapshot.role === "reviewer" &&
      run.actor !== snapshot.actor &&
      run.status === "interrupted" &&
      run.digest,
  );
  el("question").textContent =
    frame?.interrupt_payload?.question ||
    "Apply this decision to the exact digest above.";
  show(
    "fork",
    snapshot.role === "runner" && run.digest && run.rerunnable.length,
  );
  if (!previous) {
    el("fork").reset();
    el("newtopic").value = frame?.state?.topic || el("topic").value;
    el("newunits").value = frame?.state?.units || el("units").value;
  }
  el("origin").replaceChildren(
    ...run.rerunnable.map((i) => new Option("Frame " + i, i)),
  );
  if (previous && run.rerunnable.includes(Number(origin)))
    el("origin").value = origin;
  el("frames").replaceChildren(
    ...run.frames.map((frame, i) => {
      const row = node("details", "");
      row.append(
        node("summary", "Frame " + i + " · " + frame.status),
        node("pre", JSON.stringify(frame, null, 2)),
      );
      return row;
    }),
  );
  if (!frame)
    el("frames").append(
      node("p", "No checkpoint yet. Refresh to see worker progress."),
    );
}

el("login").onsubmit = (event) => {
  event.preventDefault();
  const assertion = el("assertion").value;
  el("assertion").value = "";
  act(async () => {
    client = await signIn(assertion);
    show("login", false);
    show("logout", true);
    show("refresh", true);
    await refresh("Signed in.");
  }, "Signing in…");
};
el("logout").onclick = () =>
  act(async () => {
    try {
      await client.logout();
      announce("Signed out.");
    } catch {
      announce(
        "Signed out locally. Server revocation could not be confirmed.",
        true,
      );
    } finally {
      reset();
    }
  }, "Signing out…");

el("retry").onclick = () => {
  if (pending) mutate(pending.action, ...pending.args);
};

function mutate(action, ...args) {
  act(async () => {
    const intent = JSON.stringify([action, args]);
    if (pending && pending.intent !== intent) {
      announce(
        "A previous action is unconfirmed. Retry that action before changing inputs.",
        true,
      );
      return;
    }
    pending ??= { intent, action, args, key: crypto.randomUUID() };
    let result;
    try {
      result = await client[action](...args, pending.key);
    } catch (error) {
      if ([400,401,403,404,409].includes(error.status)) pending = undefined;
      show("retry", !!pending);
      throw error;
    }
    pending = undefined;
    show("retry", false);
    const receipt = "Confirmed request for run " + result.id.slice(0, 8) + ". ";
    try {
      await refresh(receipt + "Refresh to check progress.");
    } catch (error) {
      if (error.status === 401) throw error;
      announce(receipt + "History unavailable. Refresh without resubmitting.", true);
    }
  }, "Sending request…");
}
el("new").onsubmit = (event) => {
  event.preventDefault();
  mutate("submit", el("workflow").value, {
    topic: el("topic").value,
    units: el("units").valueAsNumber,
  });
};
for (const id of ["approve", "deny"])
  el(id).onclick = () =>
    mutate("decide", selected.id, selected.digest, id === "approve");
el("fork").onsubmit = (event) => {
  event.preventDefault();
  const changes = el("changes").hidden
    ? {}
    : { topic: el("newtopic").value, units: el("newunits").valueAsNumber };
  mutate(
    "branch",
    selected.id,
    selected.digest,
    Number(el("origin").value),
    changes,
  );
};
el("disable").onsubmit = (event) => {
  event.preventDefault();
  const actor = el("actor").value.trim();
  if (
    !actor ||
    !confirm(
      "Revoke access for " +
        actor +
        " in " +
        snapshot.tenant +
        "? This ends all their sessions and blocks sign-in for the rest of this lab.",
    )
  )
    return;
  act(async () => {
    await client.revoke(actor);
    el("actor").value = "";
    await refresh("Access revoked for " + actor + ".");
  }, "Revoking access…");
};

el("export").onclick = () => act(async () => {
  const events = await client.events();
  const link = node("a", "");
  link.download = "fleet-observe.json";
  link.href = URL.createObjectURL(new Blob([JSON.stringify(events)], {type:"application/json"}));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  announce("Exported " + events.length + " Observe events.");
});
