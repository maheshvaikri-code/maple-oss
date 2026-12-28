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

export function mountSubmissions(el, data, request) {
  const reviewer = data.role === "reviewer";
  const panel = node("section", "", "panel");
  el.append(panel);
  let revision = 0;
  async function load(digest, focus = true) {
    const stamp = ++revision;
    const head = node("div", "", "head");
    const intro = node("div");
    const title = node("h2", digest ? "Proposal details" : "Workflow submissions");
    title.tabIndex = -1;
    intro.append(title, node("p", "Disposable lab · " + data.tenant + " / " + data.workspace));
    const refresh = button(digest ? "Back to queue" : "Refresh queue", () => load());
    head.append(intro, refresh);
    const status = node("p", "Reading proposals…", "pad");
    status.setAttribute("role", "status");
    panel.replaceChildren(head, status);
    if (focus) title.focus();
    let reply;
    try {
      reply = await request(digest ? {op:"inspect",sha256:digest} : {});
    } catch {
      status.textContent = "Queue unavailable. Check access and refresh.";
      return;
    }
    if (!panel.isConnected || revision !== stamp) return;
    if (!digest) {
      status.textContent = reply.items.length ?
        reply.items.length + " of 32 slots used. Records expire when this lab closes." :
        "No submissions. An author can prepare a proposal in Builder or Routes.";
      for (const item of reply.items) {
        const label = item.name + " " + item.version;
        const inspect = button("Inspect", () => load(item.sha256));
        inspect.setAttribute("aria-label", "Inspect " + label);
        panel.append(row(label, new Date(item.submitted).toLocaleString(),
          stateChip(item.state), node("span", "Execution · " + item.execution, "signal-" + tone(item.execution)), inspect));
      }
      return;
    }
    const item = reply;
    const name = item.name + " " + item.version;
    status.textContent = "Approval runs only fixed offline handlers. Conditional steps use the first declared route.";
    panel.append(row(name, "Policy " + item.policy + " · " + new Date(item.submitted).toLocaleString(),
      stateChip(item.state, item.state[0].toUpperCase() + item.state.slice(1))),
      row("SHA-256", digest));
    const definition = node("details", "", "pad");
    definition.open = true;
    definition.append(node("summary", "Submitted definition"), node("pre", item.text));
    panel.append(definition);
    if (item.state !== "pending") {
      panel.append(row("Execution", item.run || "No completed run", stateChip(item.execution),
        node("span", new Date(item.decided).toLocaleString())));
      if (item.nodes) panel.append(row("Completed nodes", item.nodes.join(" → ")));
      return;
    }
    const area = node("div", "", "pad");
    const message = node("p", item.stale ? "Policy changed. Withdraw this draft and submit a new version." :
      "Check the definition and digest before deciding.");
    message.setAttribute("role", "status");
    area.append(message);
    panel.append(area);
    if (reviewer && item.stale) return;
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
}
