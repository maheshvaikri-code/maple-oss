import { stateChip, tone } from "./states.js";
// One disposable queue. Never retain the review key across requests.
function node(tag, text = "", cls = "") {
  const item = document.createElement(tag);
  item.textContent = text;
  item.className = cls;
  return item;
}

function button(label, action, cls) {
  const item = node("button", label, cls);
  item.type = "button";
  item.onclick = action;
  return item;
}

function row(title, note, ...cells) {
  const line = node("div", "", "bench-line");
  const first = node("div");
  first.append(node("b", title), node("small", note));
  line.append(first, ...cells);
  return line;
}

function dateLabel(value) {
  const date = new Date(value);
  return value && Number.isFinite(date.getTime()) ? date.toLocaleString() : "Date unavailable";
}

function decision(state) {
  const label = state[0].toUpperCase() + state.slice(1);
  return stateChip(state === "unresolved" ? "warning" : state, label);
}

export function mountSubmissions(el, data, request, compare) {
  const reviewer = data.role === "reviewer";
  const panel = node("section", "", "panel");
  el.append(panel);
  let revision = 0;
  let filter = "all";

  function showQueue(items, status, restore) {
    const label = node("label", "Decision status");
    const select = node("select");
    for (const value of ["all", "pending", "approved", "rejected", "withdrawn", "unresolved"]) {
      select.add(new Option(value[0].toUpperCase() + value.slice(1), value));
    }
    select.value = filter;
    label.append(select);
    const tools = node("div", "", "submission-filter pad");
    const list = node("div", "", "submission-rows");
    tools.append(label, status);
    panel.append(tools, list);
    const pending = items.filter(item => item.state === "pending").length;
    function render(returnTo) {
      const visible = items.filter(item => filter === "all" || item.state === filter);
      status.textContent = items.length ?
        `Showing ${visible.length} of ${items.length} · ${pending} pending · ${items.length} of 32 slots used.` :
        "No submissions. An author can prepare a proposal in Builder or Routes.";
      if (items.length && !visible.length) {
        status.append(node("small", "No matching submissions. Select All to see every proposal."));
      }
      list.replaceChildren();
      for (const item of visible) {
        const name = item.name + " " + item.version;
        const inspect = button("Inspect", () => load(item.sha256));
        inspect.setAttribute("aria-label", "Inspect " + name);
        const note = item.state === "unresolved" ? "Do not retry. Contact the lab operator." : dateLabel(item.submitted);
        list.append(row(name, note, decision(item.state),
          node("span", "Execution · " + item.execution, "signal-" + tone(item.execution)), inspect));
        if (item.sha256 === returnTo) inspect.focus();
      }
    }
    select.onchange = () => {
      filter = select.value;
      render();
    };
    render(restore);
  }

  async function load(digest, focus = true, restore) {
    const stamp = ++revision;
    const head = node("div", "", "head");
    const intro = node("div");
    const title = node("h2", digest ? "Proposal details" : "Workflow submissions");
    title.tabIndex = -1;
    intro.append(title, node("p", "Disposable lab · " + data.tenant + " / " + data.workspace + " · Records expire when this lab closes."));
    const role = node("p");
    role.append(node("strong", reviewer ? "Reviewer" : "Author"));
    if (!digest) role.append(reviewer ?
      " · Inspect pending proposals to approve or reject them." :
      " · Share the digest with the reviewer or withdraw a pending proposal.");
    intro.append(role);
    const refresh = button(digest ? "Back to queue" : "Refresh queue", () => load(undefined, true, digest));
    head.append(intro, refresh);
    const status = node("p", "Reading proposals…", "pad");
    status.setAttribute("role", "status");
    panel.replaceChildren(head, status);
    if (focus) title.focus();
    let reply;
    try {
      reply = await request(digest ? {op:"inspect",sha256:digest} : {});
    } catch {
      status.textContent = digest ? "Proposal unavailable. Go back to the queue and check the record." :
        "Queue unavailable. Check access and refresh.";
      return;
    }
    if (!panel.isConnected || revision !== stamp) return;
    if (!digest) {
      showQueue(reply.items, status, restore);
      return;
    }
    const item = reply;
    const name = item.name + " " + item.version;
    const unresolved = item.state === "unresolved";
    if (unresolved) {
      status.classList.add("signal-amber");
      status.textContent = "Do not retry. Ask the lab operator to verify the receipt against this digest.";
    } else if (item.state === "pending" && item.stale) {
      status.classList.add("signal-amber");
      status.textContent = reviewer ? "Policy changed. Ask the author to withdraw this draft and submit a new version." :
        "Policy changed. Withdraw this draft and submit a new version.";
    } else if (item.state === "pending") {
      status.textContent = reviewer ? "Compare the SHA-256 digest with the author’s copy and check the definition." :
        "Share this digest with the reviewer so they can verify the definition.";
    } else {
      status.textContent = "Decision recorded. Check the execution result separately.";
    }
    const policy = "Policy " + item.policy;
    panel.append(row(name, unresolved ? policy : policy + " · " + dateLabel(item.submitted),
      decision(item.state)), row("SHA-256", digest));
    const definition = node("details", "", "pad");
    definition.open = true;
    definition.append(node("summary", "Submitted definition"), node("pre", item.text));
    if (compare && !reviewer) {
      panel.append(button("Compare with draft", () => compare(item)));
    }
    if (item.state !== "pending") {
      const execution = row("Execution", item.run || "No completed run", stateChip(item.execution));
      if (!unresolved) execution.append(node("span", "Decided " + dateLabel(item.decided)));
      panel.append(execution);
      if (item.nodes) panel.append(row("Completed nodes", item.nodes.join(" → ")));
      panel.append(definition);
      return;
    }
    panel.append(definition);
    if (reviewer && item.stale) return;
    const area = node("div", "", "submission-actions pad");
    const message = node("p", reviewer ?
      "Approval runs only fixed offline handlers. Conditional steps use the first declared route." :
      "Withdrawal closes this proposal without running it.");
    message.setAttribute("role", "status");
    area.append(message);
    panel.append(area);
    const key = node("input");
    if (reviewer) {
      const label = node("label","Review key");
      key.type = "password";
      key.autocomplete = "off";
      key.maxLength = 64;
      label.append(key);
      area.append(label);
    }
    const actions = node("div", "", "actions");
    area.append(actions);
    async function decide(op) {
      const body = {op,sha256:digest};
      if (reviewer) {
        if (!key.value) return key.focus();
        body.key = key.value;
        key.value = "";
      }
      for (const b of actions.children) b.disabled = true;
      key.disabled = refresh.disabled = true;
      message.className = "signal-blue";
      message.textContent = "Recording decision…";
      try {
        await request(body);
        if (panel.isConnected) await load(digest);
      } catch (error) {
        refresh.disabled = false;
        if (error.message === "reviewRefused") {
          message.className = "signal-danger";
          message.textContent = "Review refused. Check the separate key. Five invalid attempts lock review.";
          for (const b of actions.children) b.disabled = false;
          key.disabled = false;
          key.focus();
        } else {
          message.className = "signal-amber";
          message.textContent = "Decision unconfirmed. Return to the queue and check the record before acting.";
          refresh.focus();
        }
      }
    }
    if (reviewer) actions.append(button("Reject proposal", () => decide("reject")),
      button("Approve proposal", () => decide("approve"), "primary"));
    else actions.append(button("Withdraw proposal", () => decide("withdraw")));
  }
  load(undefined, false);
  return () => load(undefined, false);
}
