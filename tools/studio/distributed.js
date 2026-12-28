import { tone } from "./states.js";
// Host views are passive. Only a disposable lab can offer a change callback.
function node(tag, text = "", cls = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  if (tag === "button") el.type = "button";
  return el;
}

function field(title, detail, state) {
  const cell = node("div");
  cell.append(node("b", title, state ? "signal-" + tone(state) : ""), node("small", detail));
  return cell;
}

function operationRow(op) {
  const row = node("div", "", "bench-line");
  const credential = op.credential;
  let detail = credential ? credential.kind : "Status unavailable";
  if (credential?.kind === "oauth") {
    detail = credential.refreshing ? "OAuth refreshing" : "OAuth";
    detail += credential.expires_at == null ? " · Expiry unavailable" :
      " · Expiry " + new Date(credential.expires_at * 1000).toLocaleString();
  }
  row.append(
    field(op.operation, "Revision " + (op.revision ?? "out of range") +
      (op.attached ? " · Attached here" : " · Remote only")),
    field(op.enabled ? "Enabled" : "Disabled", op.actors + (op.actors === 1 ? " actor" : " actors"), op.enabled ? "enabled" : "disabled"),
    field("Health " + op.condition, "Circuit " + op.circuit.replaceAll("_", " ") +
      " · " + op.in_flight + " in flight", op.condition),
    field("Credential", detail, credential?.kind === "missing" ? "missing" : null)
  );
  return row;
}

function labActions(op, submit) {
  const bar = node("div", "", "actions pad");
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Disposable lab");
  const buttons = [];
  const options = [op.enabled ? "Disable" : "Enable", "Rotate", "Revoke"];
  for (const label of options) {
    const action = label.toLowerCase();
    const button = node("button", label, action === "revoke" ? "danger" : "");
    button.disabled = action === "revoke" && op.credential.kind === "missing";
    button.onclick = () => {
      const cancel = node("button", "Cancel");
      const confirm = node("button", "Confirm " + action, button.className);
      cancel.onclick = () => {
        bar.replaceChildren(...buttons);
        button.focus();
      };
      confirm.onclick = () => submit(action);
      const target = action === "rotate" || action === "revoke" ? "credential" : "operation";
      bar.replaceChildren(node("b", label + " the synthetic " + target + "?"), cancel, confirm);
      cancel.focus();
    };
    buttons.push(button);
  }
  bar.append(...buttons);
  return bar;
}

export function mountDistributed(el, request, change) {
  const panel = node("section", "", "panel");
  const head = node("div", "", "head");
  const intro = node("div");
  const refresh = node("button", "Refresh connectors");
  const status = node("p");
  status.setAttribute("role", "status");
  intro.append(node("h2", "Distributed Connect"), status);
  head.append(intro, refresh);
  const rows = node("div");
  panel.append(head, rows);
  el.append(panel);

  async function load(body) {
    if (!panel.isConnected || refresh.hasAttribute("aria-disabled")) return;
    refresh.setAttribute("aria-disabled", "true");
    if (body) refresh.focus();
    rows.replaceChildren();
    status.textContent = body ? "Updating lab…" : "Reading connector state…";
    let result = "";
    try {
      if (body) {
        const reply = await change(body);
        if (reply?.recorded !== true) throw new Error();
        result = "Lab change recorded. ";
        if (!panel.isConnected) return;
      }
      const report = await request();
      if (!panel.isConnected) return;
      refresh.textContent = "Refresh connectors";
      if (report === null) {
        status.textContent = result + "No distributed manager configured for this workspace.";
        return;
      }
      const {operations, lab, version, truncated} = report;
      const writable = lab === true && change && version && operations.length === 1;
      status.textContent = result + (lab ? "Synthetic lab" : "Workspace manager") +
        (writable ? " · Changes stay local." : " · Read only.") +
        (!operations.length ? " No operations installed." : "") +
        (truncated ? " Showing the first " + operations.length + " operations." : "");
      rows.append(...operations.map(operationRow));
      if (writable) rows.append(labActions(operations[0], action =>
        load({action, version, confirm: true})));
    } catch {
      status.textContent = body && !result ?
        "Change unconfirmed. Refresh to check for newer state before trying again." :
        result + "Connector state unavailable. Check workspace access and retry.";
      refresh.textContent = "Retry refresh";
    } finally {
      refresh.removeAttribute("aria-disabled");
    }
  }
  refresh.onclick = () => load();
  load();
}
