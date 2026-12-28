// Each selection owns a detached-on-navigation result root. Late replies cannot
// replace another queue or carry a confirmation into a different run.
import { mountSandbox } from "./sandbox.js";

function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function button(label, click, cls) {
  const b = node("button", label, cls);
  b.type = "button";
  b.onclick = click;
  return b;
}
function field(label, type = "text") {
  const wrap = node("label", label);
  const input = node("input");
  input.type = type;
  input.autocomplete = "off";
  wrap.append(input);
  return [wrap, input];
}
function panel(title, detail) {
  const box = node("section", undefined, "panel");
  const head = node("div", undefined, "head");
  const intro = node("div");
  intro.append(node("h2", title), node("p", detail));
  head.append(intro);
  box.append(head);
  return box;
}
function line(title, subtitle, ...items) {
  const row = node("div", undefined, "bench-line");
  const name = node("div");
  name.append(node("b", title), node("small", subtitle));
  row.append(name, ...items);
  return row;
}
function status(text) {
  const p = node("p", text, "pad");
  p.setAttribute("role", "status");
  return p;
}
function focus(el) {
  el.tabIndex = -1;
  el.focus();
}

export function mountWorkbench(root, data, api, initial = "Run history") {
  const toolbar = node("div", undefined, "bench-tools");
  toolbar.setAttribute("role", "group");
  toolbar.setAttribute("aria-label", "Workspace tools");
  root.append(toolbar);
  const views = new Map([
    ["Run history", el => history(el, data, api)],
    ["Evals & Observe", el => scores(el, api)],
    ["Connect", el => catalog(el, api)],
    ["Mailbox", el => address(el, api)],
    ["Recovery", el => recovery(el, data.workspace, api)],
  ]);
  if (data.role === "author")
    views.set("Graph lab", el => mountSandbox(el, body => api("sandbox", body)));
  function select(name) {
    const content = node("div");
    root.replaceChildren(toolbar, content);
    for (const b of toolbar.children)
      b.setAttribute("aria-pressed", String(b.textContent === name));
    views.get(name)(content);
  }
  for (const name of views.keys())
    toolbar.append(button(name, () => select(name)));
  select(views.has(initial) ? initial : "Run history");
}

function history(el, data, api) {
  const box = panel("Workflow review", data.tenant + " / " + data.workspace +
    " · Up to 50 runs per page. Refresh to check for changes.");
  const tabs = node("div", undefined, "bench-tools pad");
  const content = node("div");
  box.append(tabs, content);
  el.append(box);
  const queues = {all:"All runs", approval:"Awaiting approval", uncertain:"Uncertain effects"};
  for (const [key, name] of Object.entries(queues))
    tabs.append(button(name, () => load(key)));
  async function load(queue, cursors = [""], notice = "") {
    for (const b of tabs.children)
      b.setAttribute("aria-pressed", String(b.textContent === queues[queue]));
    const page = node("div");
    content.replaceChildren(page);
    page.append(status("Reading workflow history…"));
    let result;
    try {
      result = await api("history", { queue, cursor:cursors.at(-1) });
    } catch {
      page.replaceChildren(status("History unavailable. Check reporting access and retry."),
        button("Retry history", () => load(queue,cursors)));
      return;
    }
    if (!page.isConnected) return;
    page.replaceChildren(status(notice + "Page " + cursors.length + " · " +
      (result.runs.length ? result.runs.length + " runs shown" : "No runs in this queue.")));
    const detail = node("div");
    for (const run of result.runs) {
      const open = button("Inspect run", () => {
        const body = node("div");
        detail.replaceChildren(body);
        inspect(body,run,data,api,() => load(queue,[""],"Approval recorded. "));
        focus(body);
      });
      page.append(line(run.workflow, run.id, node("span",run.state.replaceAll("_"," ")),
        node("span",new Date(run.created).toLocaleString()),open));
    }
    const pages = node("div",undefined,"actions");
    if (cursors.length > 1) pages.append(button("Newer runs", () => load(queue,cursors.slice(0,-1))));
    if (result.next) pages.append(button("Older runs", () => load(queue,[...cursors,result.next])));
    if (pages.childElementCount) page.append(pages);
    page.append(detail);
    if (cursors.length > 1 || notice) focus(page);
  }
  load("all");
}

async function inspect(el,run,data,api,complete) {
  el.append(line(run.workflow,run.id,node("b",run.state.replaceAll("_"," "))));
  for (const task of run.tasks)
    el.append(line(task.name,"Stage " + (task.stage+1),node("span",task.agent || "Unassigned"),node("span",task.state)));
  if (run.state === "needs_reconciliation")
    el.append(status("Uncertain effect. Verify the provider receipt against this task before any retry. Only the authorized operator can reconcile it."));
  if (run.state === "awaiting_approval") {
    if (data.labReview) {
      const area = node("div",undefined,"pad");
      area.append(button("Review lab approval", () => preview(area,run.id,api,complete)));
      el.append(area);
    } else el.append(status("A separate workflow approver must decide this revision. Policy review grants no workflow authority."));
  }
  const events = panel("Revision history","Latest 100 events, oldest first. The task snapshot may predate these events.");
  const state = status("Reading events…");
  events.append(state);
  el.append(events);
  try {
    const result = await api("timeline",{id:run.id});
    state.textContent = result.more ? "Earlier events omitted." : result.events.length ? "Retained events" : "No events available.";
    for (const event of result.events)
      events.append(line(event.kind.replaceAll("_"," "),"Revision " + event.revision,node("time",new Date(event.at).toLocaleString())));
  } catch {
    state.textContent = "Events unavailable. Check reporting permissions.";
  }
}

async function preview(area,id,api,complete) {
  area.replaceChildren(status("Checking the current revision…"));
  try {
    const item = await api("lab-review",{id});
    if (!area.isConnected) return;
    const [label,key] = field("Workflow approval key","password");
    key.maxLength = 64;
    const approve = button("Approve lab revision", async () => {
      if (!key.value) return key.focus();
      approve.disabled = true;
      const pending = api("lab-review",{id, revision:item.revision, key:key.value});
      key.value = "";
      area.replaceChildren(status("Recording approval…"));
      try {
        const result = await pending;
        if (area.isConnected && result.approved) complete();
      } catch {
        area.replaceChildren(status("Approval unconfirmed. Refresh and verify the run before trying again."));
      }
    },"primary");
    area.replaceChildren(node("h3","Disposable lab only"),
      node("p",item.workflow + " v" + item.version + " · Revision " + item.revision + " · Stage " + (item.stage+1)),
      node("p",item.tasks.join(", ")),label,approve,
      button("Cancel review",() => area.replaceChildren(status("Review cancelled. Inspect the run again to reopen."))));
    key.focus();
  } catch {
    area.replaceChildren(status("Review unavailable. Refresh and check the current revision."));
  }
}

async function scores(el,api) {
  const progress = status("Sampling workspace sources…");
  el.append(progress);
  try {
    const sample = await api("operations");
    const info = panel("Source health", "Sampled " + new Date(sample.at).toLocaleString());
    for (const s of sample.sources)
      info.append(line(s.name,s.status,node("span",s.latency_ms === null ? "No timing" : s.latency_ms + " ms")));
    el.replaceChildren(info);
    const observe = sample.observe;
    if (!observe) {
      info.append(status("No Observe sample. Check the dedicated workspace ledger and its reporting permissions."));
      return;
    }
    const box = panel("Evaluation results", (observe.partial ? "Partial coverage" : "Last 15 minutes") +
      " · " + observe.events + " events. Scores average only scored events. Costs are in nano-USD.");
    const tabs = node("div",undefined,"bench-tools pad");
    const rows = node("div");
    function show(dim) {
      rows.replaceChildren();
      for (const b of tabs.children) b.setAttribute("aria-pressed",String(b.value === dim));
      const items = observe.evaluations[dim];
      if (!items.length) rows.append(status("No recorded " + dim + " events in this window."));
      for (const r of items) {
        const score = r.quality_bp === null ? "No score" : (r.quality_bp / 100).toFixed(2) + "%";
        rows.append(line(r.name,r.scored + " of " + r.count + " scored · " + r.errors + " errors",
          node("b",score), node("span","p95 " + (r.p95_ms === null ? "unknown" : r.p95_ms + " ms")),
          node("span",(r.tokens ?? "Unknown") + " tokens · " + (r.cost_nusd ?? "Unknown") + " nUSD · " + r.missing_rates + " unpriced")));
      }
    }
    for (const dim of ["agent","workflow"]) {
      const b = button("By " + dim,() => show(dim));
      b.value = dim;
      tabs.append(b);
    }
    box.append(tabs,rows);
    show("agent");
    const traces = button("Inspect traces");
    traces.dataset.action = "Operations";
    tabs.append(traces);
    el.prepend(box);
  } catch {
    el.replaceChildren(status("Could not load evaluation results. Refresh to retry."));
  }
}

async function catalog(el,api) {
  const box = panel("Connect operations","Built-in contracts only. Deployment, credentials and service health are unverified.");
  const [label,query] = field("Find operation","search");
  label.className = "pad";
  query.placeholder = "Operation, category or family";
  query.maxLength = 128;
  const count = status("Reading contracts…");
  const rows = node("div");
  box.append(label,count,rows);
  el.append(box);
  try {
    const {operations} = await api("connect");
    query.oninput = () => {
      const text = query.value.trim().toLowerCase();
      const matches = operations.filter(op => [op.operation,op.family,op.category].some(v => v.toLowerCase().includes(text)));
      count.textContent = matches.length + " of " + operations.length + " operations";
      rows.replaceChildren(...matches.map(op => line(op.operation,op.family + " · " + op.category,
        node("span",op.fields.join(", ")),node("span",op.approval ? "Approval required" : "No contract approval"),
        node("span",op.qualification))));
    };
    query.oninput();
  } catch {
    count.textContent = "Catalog unavailable. Refresh to retry.";
    query.disabled = true;
  }
}

function address(el,api) {
  const box = panel("Mailbox address","Check an AgentInbox or WorkBox address locally. This does not contact the domain or deliver a message.");
  const form = node("form",undefined,"pad");
  const [label,input] = field("Agent address");
  input.maxLength = 320;
  input.placeholder = "research#aroora.ai";
  input.required = true;
  const check = button("Check address");
  check.type = "submit";
  const result = status("");
  form.append(label,check,result);
  box.append(form);
  el.append(box);
  input.oninput = () => { result.textContent = ""; };
  form.onsubmit = async e => {
    e.preventDefault();
    input.disabled = check.disabled = true;
    result.textContent = "Checking…";
    try {
      const value = await api("mailbox",{address:input.value});
      result.textContent = value.profile + " · " + JSON.stringify(value.address) + " · URL component " + value.url;
    } catch (err) {
      result.textContent = err.message === "400" ? "Use a valid name#domain address." : "Address check unavailable.";
    } finally {
      input.disabled = check.disabled = false;
    }
  };
}

function recovery(el,workspace,api) {
  const box = panel("Recovery evidence","Compare two MAPLE v1 evidence exports for " + workspace +
    ". Use independent SHA-256 records. Matching exports alone cannot authorize promotion.");
  const form = node("form",undefined,"pad");
  const pairs = ["Reference","Restored"].map(name => {
    const [a,file] = field(name + " manifest","file");
    const [b,digest] = field(name + " SHA-256");
    file.required = digest.required = true;
    digest.pattern = "[0-9a-f]{64}";
    form.append(a,b);
    return {file,digest};
  });
  const check = button("Compare evidence");
  check.type = "submit";
  const result = status("");
  form.append(check,result);
  box.append(form);
  el.append(box);
  form.oninput = () => { result.textContent = ""; };
  form.onsubmit = async event => {
    event.preventDefault();
    const fields = [...form.elements];
    fields.forEach(f => {f.disabled=true;});
    result.textContent = "Checking manifests…";
    try {
      const [before,after] = await Promise.all(pairs.map(async ({file,digest}) => {
        const f = file.files[0];
        if (!f || f.size > 16384) throw Error("400");
        const text = new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer());
        return {text,digest:digest.value};
      }));
      const report = await api("recovery",{before,after});
      result.textContent = report.different.length ? "Differences in " + report.different.join(", ") :
        "All " + report.categories + " categories match. Verify fencing and custody separately.";
    } catch (err) {
      result.textContent = err.message === "400" ? "Check both workspace exports, file sizes (16 KiB maximum) and recorded digests." : "Comparison unavailable. No recovery decision was made.";
    } finally {
      fields.forEach(f => {f.disabled=false;});
    }
  };
}
