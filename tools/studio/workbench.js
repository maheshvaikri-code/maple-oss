import { mountDelivery } from "./graph-lifecycle.js";
import { stateChip, tone } from "./states.js";
// Each selection owns a detached-on-navigation result root. Late replies cannot
// replace another queue or carry a confirmation into a different run.
import { mountIncidents } from "./incidents.js";
import { mountTrends } from "./trends.js";
import { mountSubmissions } from "./submissions.js";
import { mountRoutes } from "./routes.js";
import { mountDistributed } from "./distributed.js";
import { mountExtensions } from "./extensions.js";
import { mountWorkflowProject } from "./workflow-project.js";
import { mountBuilder } from "./builder.js";
import { mountComparison } from "./comparison.js";
import { mountInstalled } from "./installed.js";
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

function registered(el, api, production) {
  const host = node("section", "Loading registered graphs…", "panel");
  host.id = "graph-runtime";
  el.append(host);
  import("./graph-runtime.js")
    .then(({ mountRuntime }) => {
      if (host.isConnected) return mountRuntime(host, body => api("graph-runtime", body), { production });
    })
    .catch(() => { host.textContent = "Could not load registered graphs. Refresh to retry."; });
}

export function mountWorkbench(root, data, api, initial = "Run history", queue, page, workflowDrafts) {
  if (data.productionRuntime && ["Workflows", "Graph Designer"].includes(page))
    return registered(root, api, true);
  const toolbar = node("div", undefined, "bench-tools");
  toolbar.setAttribute("role", "group");
  toolbar.setAttribute("aria-label", "Project tools");
  const outlet = node("div");
  root.append(toolbar, outlet);
  const views = new Map([
    ["Run history", el => history(el, data, api, queue, page)],
    ["Incidents", (el, id) => mountIncidents(el, body => api("incidents", body), id)],
    ["Timeline", el => investigation(el, data, api, id => select("Incidents", id))],
    ["Trends", el => mountTrends(el, body => api("trends", body), page === "Cost & Tokens" ? "tokens" : undefined)],
    ["Evals & Observe", el => scores(el, api)],
    ["Comparison", el => mountComparison(el, snapshot(el, api, "comparison", page === "Benchmarks" && benchmark))],
    ["Campaign", el => campaign(el, api)],
    ["Connect", el => catalog(el, api, page === "Connectors")],
    ["Installed", el => mountInstalled(el, () => api("installed"))],
    ["Distributed", el => {
      const area = node("div");
      const read = snapshot(el, api, "distributed",
        page === "Secrets" ? credentials : page === "Distributed Runtime" && runtime, area);
      mountDistributed(el, read, data.labConnect ? body => {
        // A lost response can hide a completed change. Only a fresh read restores the panel.
        area.replaceChildren();
        return api("lab-connect", body);
      } : null);
    }],
    ["Extensions", el => mountExtensions(el, () => api("extensions"))],
    ["Web report", webReport],
    ["Mailbox", el => address(el, api)],
    ["Recovery", el => recovery(el, data.workspace, api)],
  ]);
  if (data.role === "author") views.set("Eval lab", el => experiments(el,api));
  if (data.role === "author")
    views.set("Graph lab", el => mountSandbox(el, body => api("sandbox", body)));
  function revealSelection() {
    if (toolbar.scrollHeight <= toolbar.clientHeight) return;
    const selected = toolbar.querySelector('[aria-pressed="true"]');
    toolbar.scrollTop = selected.offsetTop - (toolbar.clientHeight - selected.offsetHeight) / 2;
  }
  let selectedName;
  function select(name, id) {
    if (selectedName === name) return;
    selectedName = name;
    const content = node("div");
    outlet.replaceChildren(content);
    for (const b of toolbar.children)
      b.setAttribute("aria-pressed", String(b.textContent === name));
    revealSelection();
    views.get(name)(content, id);
    if (id) focus(content);
  }
  const submissions = data.labSubmissions ? body => api("submissions", body) : null;
  if (submissions) views.set("Submissions", el => mountSubmissions(el, data, submissions));
  if (data.role === "author") {
    const request = body => api("sandbox", body);
    for (const [name, mount] of [["Builder", mountBuilder], ["Routes", mountRoutes]])
      views.set(name, el => mount(el, request, text => proposal(el, text, request, submissions)));
  }
  function project(host, builder) {
    if (!data.workflowLibrary || !submissions) return;
    const area = node("section");
    host.prepend(area);
    mountWorkflowProject(area, async body => {
      try {
        return await submissions({ ...body, op: "workflow" });
      } catch (error) {
        throw Error({
          400: "Check the project label, step names, types, mappings and trigger settings.",
          409: "Change refused. Refresh the library and check the current revision, release, limits or trigger before retrying.",
          reviewRefused: "Access refused. Check your role and workflow review key.",
        }[error.message] || "Result unconfirmed. Refresh the library and inspect the saved versions and runs before retrying.");
      }
    }, builder);
  }
  if (page === "Workflows" && data.workflowLibrary && data.role === "reviewer") {
    views.set("Submissions", el => {
      const queue = node("div");
      el.append(queue);
      project(el, null);
      mountSubmissions(queue, data, submissions);
    });
  }
  if (page === "Workflows" && data.role === "author") {
    views.set("Builder", el => {
      const request = body => api("sandbox", body);
      const editor = node("div");
      const queue = node("div", "", "workflow-queue");
      el.append(editor, queue);
      let reload;
      const builder = mountBuilder(editor, request, text =>
        proposal(editor, text, request, submissions, () => reload?.()), true, workflowDrafts);
      if (data.workflowLibrary) {
        editor.querySelector(".workflow-editor .head p").textContent =
          "Save draft keeps steps and budget in this session. Save to project also keeps the configuration.";
        editor.querySelectorAll(".workflow-editor .head p")[1].textContent =
          "These checks and Prepare for review use only the ordered path. Use Test plan and Request deployment for configured handlers.";
      }
      project(el, builder);
      if (submissions) reload = mountSubmissions(queue, data, submissions, builder.compare);
    });
  }
  if (page === "Graph Designer" && data.labGraph) {
    const routes = views.get("Routes");
    views.set("Routes", (el) => {
      const host = node("section");
      host.id = "graph-designer";
      host.textContent = "Loading graph designer…";
      el.append(host);
      if (data.graphLifecycle) {
        const delivery = node("div");
        el.append(delivery);
        mountDelivery(delivery, data.role, api, page);
      }
      import("./graph-designer.js")
        .then(({ mountGraph }) => {
          if (host.isConnected) return mountGraph(host, api, data.graphLifecycle);
        })
        .catch(() => {host.textContent = "Could not load Graph Designer. Refresh to retry.";});
      if (routes) {
        const details = node("details", undefined, "panel pad");
        const form = node("div");
        details.append(node("summary","Workflow proposals · Separate route builder"),
          node("p","This form prepares a separate conditional or parallel workflow for independent review. Designer simulations cannot approve or release work."),form);
        el.append(details);
        routes(form);
      }
    });
  }
  if (page === "Graph Designer" && data.graphRuntime) {
    const designer = data.labGraph && views.get("Routes");
    views.set("Routes", el => {
      registered(el, api, false);
      if (designer) designer(el);
    });
  }
  for (const name of views.keys())
    toolbar.append(button(name, () => select(name)));
  select(views.has(initial) ? initial : "Run history");
  const resize = new ResizeObserver(() => {
    if (toolbar.isConnected) revealSelection();
    else resize.disconnect();
  });
  resize.observe(toolbar);
}

function history(el, data, api, initial, destination) {
  const tasks = destination === "Tasks & Queues";
  const durable = destination === "Durable State";
  const box = panel(tasks ? "Task assignments" : durable ? "Persisted runs" : "Workflow review", data.tenant + " / " + data.workspace +
    " · Up to 50 runs per page. Refresh to check for changes.");
  const tabs = node("div", undefined, "bench-tools pad");
  const content = node("div");
  box.append(tabs, content);
  el.append(box);
  const queues = {all:"All runs", approval:"Awaiting approval", uncertain:"Uncertain effects"};
  for (const [key, name] of Object.entries(queues))
    tabs.append(button(name, () => load(key)));
  async function load(queue, cursors = [""], notice = "") {
    el.closest("#workbench").dataset.queue = queue;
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
    const rows = node("div");
    const entries = tasks ? result.runs.flatMap(run => run.tasks.map(task => ({run,task}))) :
      result.runs.map(run => ({run}));
    if (tasks || durable) {
      const [label, search] = field(tasks ? "Find task, agent or state" : "Find workflow, state or run ID", "search");
      label.className = "pad";
      const filtered = status("");
      page.append(label, filtered);
      search.oninput = () => {
        const text = search.value.toLowerCase().trim();
        detail.replaceChildren();
        const matches = entries.filter(({run,task}) =>
          [run.workflow, run.id, run.state, task?.name, task?.state, task && (task.agent || "Unassigned")]
            .some(value => value?.toLowerCase().includes(text)));
        filtered.textContent = matches.length + " of " + entries.length + (tasks ? " tasks" : " runs") + " on this page";
        show(matches);
      };
      search.oninput();
    } else show(entries);
    page.append(rows);
    function show(matches) {
      rows.replaceChildren();
      for (const {run,task} of matches) {
        const open = button(durable ? "Explore revisions" : "Inspect run", () => {
          const body = node("div");
          detail.replaceChildren(body);
          inspect(body,run,data,api,() => load(queue,[""],"Approval recorded. "), durable);
          focus(body);
        });
        rows.append(task ? line(task.name, run.workflow + " · Stage " + (task.stage + 1),
          node("span",task.agent || "Unassigned"), stateChip(task.state), open) :
          line(run.workflow, run.id, stateChip(run.state),
            node("span",durable ? run.tasks.length + " tasks · " +
              new Set(run.tasks.map(t => t.stage)).size + " stages" : new Date(run.created).toLocaleString()),open));
      }
    }
    const pages = node("div",undefined,"actions");
    if (cursors.length > 1) pages.append(button("Newer runs", () => load(queue,cursors.slice(0,-1))));
    if (result.next) pages.append(button("Older runs", () => load(queue,[...cursors,result.next])));
    if (pages.childElementCount) page.append(pages);
    page.append(detail);
    if (cursors.length > 1 || notice) focus(page);
  }
  load(Object.hasOwn(queues, initial) ? initial : "all");
}

async function inspect(el,run,data,api,complete,durable) {
  el.append(line(run.workflow,run.id,stateChip(run.state)));
  for (const task of run.tasks)
    el.append(line(task.name,"Stage " + (task.stage+1),node("span",task.agent || "Unassigned"),stateChip(task.state,task.state)));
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
    const render = event => line(event.kind.replaceAll("_"," "),"Revision " + event.revision,
      node("time",new Date(event.at).toLocaleString()));
    if (durable && result.events.length) {
      const list = node("div");
      const [label, select] = choice("Event type", ["All events", ...new Set(result.events.map(e => e.kind))]);
      select.onchange = () => list.replaceChildren(...result.events
        .filter(e => !select.selectedIndex || e.kind === select.value).map(render));
      events.append(label, list);
      select.onchange();
    } else events.append(...result.events.map(render));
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
      } catch (error) {
        area.replaceChildren(status(error.message === "reviewRefused"
          ? "Workflow approval refused. Check the separate key and inspect again. Five invalid attempts lock this lab."
          : "Approval unconfirmed. Refresh and verify the run before trying again."));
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
  const progress = status("Sampling project sources…");
  el.append(progress);
  try {
    const sample = await api("operations");
    const info = panel("Source health", "Sampled " + new Date(sample.at).toLocaleString());
    for (const s of sample.sources)
      info.append(line(s.name,s.status,node("span",s.latency_ms === null ? "No timing" : s.latency_ms + " ms")));
    el.replaceChildren(info);
    const observe = sample.observe;
    if (!observe) {
      info.append(status("No Observe sample. Check the dedicated project ledger and its reporting permissions."));
      return;
    }
    const box = panel("Evaluation results", (observe.partial ? "Partial coverage" : "Last 15 minutes") +
      " · " + observe.events + " events. Scores average only scored events. Costs are in nano-USD.");
    const tabs = node("div",undefined,"bench-tools pad");
    const rows = node("div");
    function show(dim) {
      rows.replaceChildren();
      for (const b of tabs.querySelectorAll("button[value]")) b.setAttribute("aria-pressed",String(b.value === dim));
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

async function catalog(el,api,focused) {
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
    const [filter, approval] = choice("Contract approval", ["Any","Required","Not required"]);
    if (focused) box.insertBefore(filter,count);
    approval.onchange = () => query.oninput();
    query.oninput = () => {
      const text = query.value.trim().toLowerCase();
      const matches = operations.filter(op =>
        (!approval.selectedIndex || Boolean(op.approval) === (approval.selectedIndex === 1)) &&
        [op.operation,op.family,op.category,...op.fields].some(v => v.toLowerCase().includes(text)));
      count.textContent = matches.length + " of " + operations.length + " operations";
      rows.replaceChildren(...matches.map(op => line(op.operation,op.family + " · " + op.category,
        node("span",op.fields.join(", ")),node("span",op.approval ? "Approval required" : "No contract approval"),
        node("span",op.qualification), ...(focused ? [installationCheck(op,api)] : []))));
    };
    query.oninput();
  } catch {
    count.textContent = "Catalog unavailable. Refresh to retry.";
    query.disabled = true;
  }
}

function installationCheck(op,api) {
  const area = node("div");
  const check = button("Check installation",async () => {
    check.disabled = true;
    const result = status("Reading installation…");
    area.replaceChildren(check,result);
    try {
      const report = await api("installed");
      const item = report?.operations.find(item => item.operation === op.operation);
      result.textContent = item ? [item.enabled ? "Enabled" : "Disabled",item.compatibility,
        item.actors + " actors",item.condition].join(" · ") :
        !report ? "No project manager." : report.truncated ? "Not in partial snapshot." : "Not installed.";
    } catch {
      result.textContent = "Installation unavailable. Retry the check.";
    } finally {
      check.disabled = false;
    }
  });
  area.append(check);
  return area;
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
  const comparison = node("div");
  form.append(check,result);
  box.append(form,comparison);
  el.append(box);
  form.oninput = () => { result.textContent = ""; comparison.replaceChildren(); };
  form.onsubmit = async event => {
    event.preventDefault();
    const fields = [...form.elements];
    fields.forEach(f => {f.disabled=true;});
    comparison.replaceChildren();
    result.textContent = "Checking manifests…";
    try {
      const [before,after] = await Promise.all(pairs.map(async ({file,digest}) => {
        const f = file.files[0];
        if (!f || f.size > 16384) throw Error("400");
        const text = new TextDecoder("utf-8",{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer());
        return {text,digest:digest.value};
      }));
      const report = await api("recovery",{before,after});
      const left = JSON.parse(before.text).categories;
      const right = JSON.parse(after.text).categories;
      const [label,filter] = choice("Category comparison",["All categories","Differences only"]);
      const rows = node("div");
      comparison.append(label,rows);
      filter.onchange = () => {
        const names = filter.selectedIndex ? report.different : Object.keys(left).sort();
        rows.replaceChildren(...names.map(name => line(name,
          report.different.includes(name) ? "Different" : "Match",
          node("span","Reference count " + left[name].count),node("span","Restored count " + right[name].count),
          node("span",left[name].sha256 === right[name].sha256 ? "Digest matches" : "Digest changed"))));
        if (!names.length) rows.append(status("No differences found."));
      };
      filter.onchange();
      result.textContent = report.different.length ? "Differences in " + report.different.join(", ") :
        "All " + report.categories + " categories match. Verify fencing and custody separately.";
    } catch (err) {
      result.textContent = err.message === "400" ? "Check both workspace exports, file sizes (16 KiB maximum) and recorded digests." : "Comparison unavailable. No recovery decision was made.";
    } finally {
      fields.forEach(f => {f.disabled=false;});
    }
  };
}

function experiments(el,api) {
  const box = panel("Evaluate a fixture","Compare synthetic output and ordered tool names using EvaluationHarness. No tool is invoked.");
  const form = node("form",undefined,"pad");
  const inputs = {};
  for (const [key,title,value] of [
    ["expected","Expected output","approved"],["observed","Observed output","approved"],
    ["tools","Expected tools, in order","lookup, verify"],["actual","Observed tools, in order","lookup, verify"],
  ]) {
    const [label,input] = field(title);
    input.value = value;
    input.maxLength = 1024;
    input.required = true;
    inputs[key] = input;
    form.append(label);
  }
  const run = button("Evaluate fixture");
  run.type = "submit";
  const result = status("");
  form.append(run,result);
  box.append(form);
  form.oninput = () => {result.textContent = "";};
  form.onsubmit = async event => {
    event.preventDefault();
    const body = {op:"evaluate"};
    for (const [k,input] of Object.entries(inputs)) body[k] = input.value;
    const controls = [...form.elements];
    controls.forEach(c => {c.disabled=true;});
    result.textContent = "Checking fixture…";
    try {
      const report = await api("sandbox",body);
      result.textContent = report.passed ? "Matched output and tool order." :
        "Mismatch · " + report.checks.join(" · ").replaceAll("_"," ").toLowerCase();
    } catch {
      result.textContent = "Evaluation unavailable. Check the output and up to 32 comma-separated tool names.";
    } finally {
      controls.forEach(c => {c.disabled=false;});
    }
  };
  const bot = panel("MAPLE Bot","Ask the optional local Bot about the built-in returns policy. Only the sample corpus is available.");
  const area = node("div",undefined,"pad");
  const [label,question] = field("Sample question");
  question.value = "unused items";
  question.maxLength = 512;
  const answer = status("");
  question.oninput = () => {answer.textContent="";};
  const ask = button("Ask demo Bot",async () => {
    ask.disabled = question.disabled = true;
    answer.textContent = "Checking sample…";
    try {
      const reply = await api("sandbox",{op:"bot",question:question.value});
      answer.textContent = reply.available ? reply.answer || "No matching passage." : "MAPLE Bot is not installed in the Studio environment.";
    } catch {
      answer.textContent = "Unable to check this question. Use up to 512 printable characters.";
    } finally {
      ask.disabled = question.disabled = false;
    }
  });
  area.append(label,ask,answer);
  bot.append(area);
  el.className = "split";
  el.append(box,bot);
}

// Read only the allowlisted summary fields. No file contents leave the page.
function webReport(el) {
  const box = panel("MAPLE Web report","Inspect an unverified maple-web-observe.json export locally. Counts come from the trace rows. No upload or ledger import.");
  const [label,file] = field("Web Observe report","file");
  label.className = "pad";
  const result = status("Select a version 1 report up to 128 KiB.");
  const rows = node("div");
  box.append(label,result,rows);
  el.append(box);
  file.onchange = async () => {
    rows.replaceChildren();
    file.disabled = true;
    try {
      const f = file.files[0];
      if (!f || f.size > 131072) throw Error();
      const report = JSON.parse(await f.text());
      if (report.producer !== "maple-web" || report.version !== 1 ||
          !Array.isArray(report.traces) || report.traces.length > 50) throw Error();
      const items = report.traces.map(t => {
        if (!["comparison","summary","classification"].includes(t.workflow) ||
            !["ok","miss","review","failed","cancelled","timeout"].includes(t.status) ||
            !["pass","mismatch","unscored"].includes(t.grade) ||
            !Number.isFinite(t.durationMs) || t.durationMs < 0 || t.durationMs > Number.MAX_SAFE_INTEGER) throw Error();
        return line(t.workflow,t.status,node("span",t.grade),node("span",t.durationMs.toFixed(1) + " ms"));
      });
      const mismatches = report.traces.filter(t => t.grade === "mismatch").length;
      result.textContent = items.length + (items.length === 1 ? " trace · " : " traces · ") + mismatches + (mismatches === 1 ? " mismatch" : " mismatches") + " · Unverified local report";
      const [label,filter] = choice("Trace grade", ["All grades","mismatch","pass","unscored"]);
      const list = node("div");
      rows.replaceChildren(label,list);
      filter.onchange = () => {
        const indexes = items.map((_,i) => i).filter(i =>
          !filter.selectedIndex || report.traces[i].grade === filter.value);
        const durations = indexes.map(i => report.traces[i].durationMs).sort((a,b) => a-b);
        list.replaceChildren(status(indexes.length ? indexes.length + " shown · p95 " +
          durations[Math.ceil(durations.length * .95)-1].toFixed(1) + " ms" : "No matching traces."),
          ...indexes.map(i => items[i]));
      };
      filter.onchange();
    } catch {
      result.textContent = "Invalid Web report. Select a version 1 export with up to 50 traces.";
    } finally {
      file.disabled = false;
    }
  };
}

async function campaign(el, api) {
  const box = panel("Evaluation campaign", "Read-only results from the disposable Workbench lab.");
  const message = status("Reading campaign receipts…");
  box.append(message);
  el.append(box);
  try {
    const report = await api("campaign");
    if (!report) {
      message.textContent = "No campaign attached. The isolated --workbench lab includes a two-worker exercise.";
      return;
    }
    message.textContent = report.passed + " passed · " + report.failed + " failed";
    box.append(node("p", "New results after replay: " + report.replayed +
      ". The deliberate mismatch demonstrates a failed evaluation on a completed job.", "pad"));
    const detail = node("section", undefined, "pad");
    for (const item of report.cases) {
      const inspectCase = button("View revisions", async () => {
        const region = node("div");
        const summary = status("Loading revisions…");
        region.append(node("h3", item.name), summary);
        detail.replaceChildren(region);
        focus(region);
        try {
          const { events, more } = await api("timeline", {id:item.id});
          summary.textContent = more ? "Latest 100 revisions" :
            events.length ? "Recorded revisions" : "No revisions available.";
          for (const event of events)
            region.append(line(event.kind, "Revision " + event.revision,
              node("time", new Date(event.at).toLocaleString())));
        } catch {
          summary.textContent = "Revision history unavailable. Check reporting access and try again.";
        }
      });
      inspectCase.setAttribute("aria-label", "View revisions for " + item.name);
      box.append(line(item.name,item.id,node("span",item.worker),
        stateChip(item.passed ? "passed" : "failed", item.passed ? "Passed" : "Failed"),inspectCase));
    }
    box.append(detail);
  } catch {
    message.textContent = "Campaign unavailable. Check project access and refresh.";
  }
}

function investigation(el, data, api, inspect) {
  const box = panel("Run timeline", "Match durable revisions with reported Observe events by workflow and exact run UUID. Times are UTC.");
  const form = node("form", undefined, "pad");
  const [label, input] = field("Run UUID");
  input.required = true;
  input.maxLength = 36;
  const submit = node("button", "Investigate run", "primary");
  const actions = node("div", undefined, "actions");
  actions.append(submit);
  form.append(label, actions);
  const recent = node("div");
  for (const run of (data.runs || []).slice(0,5)) {
    const open = button("Investigate", () => {
      input.value = run.id;
      form.requestSubmit();
      input.focus();
    });
    open.setAttribute("aria-label", "Investigate " + run.id);
    recent.append(line(run.workflow, run.id, open));
  }
  const result = node("div");
  box.append(form, result);
  el.append(box);
  const clear = () => result.replaceChildren(recent);
  input.oninput = clear;
  clear();
  form.onsubmit = async event => {
    event.preventDefault();
    const pending = status("Reading run history…");
    result.replaceChildren(pending);
    let run;
    try {
      run = await api("investigate", {id:input.value.trim()});
    } catch {
      pending.textContent = "Unable to read this run. Check the UUID and reporting access, then retry.";
      return;
    }
    if (!pending.isConnected) return;
    if (!run) {
      pending.textContent = "No revisions found for this run in the current workspace.";
      return;
    }
    pending.textContent = run.workflow + " · " + run.events.length + " revisions" +
      (run.more ? " (latest 100)" : "") + " · " +
      (!run.observed ? "Observe unavailable" : run.observed.events.length + (run.observed.events.length === 1 ? " reported event" : " reported events") +
        (run.observed.more ? " (latest 100)" : ""));
    result.append(line(run.workflow,run.id,button("Open task details", () => inspect(run.id))));
    if (run.case) {
      const outcome = line(run.case.name + (run.case.passed ? " · Passed" : " · Failed"),
        "Evaluation outcome · " + run.case.worker);
      outcome.querySelector("b").className = run.case.passed ? "signal-good" : "signal-danger";
      result.append(outcome);
    }
    const rows = run.events.map(e => ({at:Date.parse(e.at), title:e.kind, state:e.kind, detail:"Revision " + e.revision}));
    for (const e of run.observed?.events || []) {
      const metrics = [e.agent];
      if (e.score !== null) metrics.push(e.score / 100 + "% score");
      if (e.duration !== null) metrics.push(e.duration + " ms");
      if (e.tokens !== null) metrics.push(e.tokens + " tokens");
      if (e.cost !== null) metrics.push(e.cost + " nano-USD");
      rows.push({at:e.at, state:e.status, title:"Observe · " + e.kind + " · " + e.status, detail:metrics.join(" · ")});
    }
    for (const row of rows.sort((a,b) => a.at - b.at)) {
      const entry = line(row.title,row.detail,node("time",new Date(row.at).toISOString()));
      entry.querySelector("b").className = "signal-" + tone(row.state);
      result.append(entry);
    }
  };
}

function proposal(el, text, request, submissions, refreshQueue) {
  const dialog = node("dialog");
  dialog.setAttribute("aria-labelledby","proposal-title");
  const title = node("h2","Prepare for review");
  title.id = "proposal-title";
  const graph = JSON.parse(text);
  const form = node("form");
  const [label, version] = field("Release version");
  version.required = true;
  version.maxLength = 63;
  version.pattern = "[A-Za-z0-9][A-Za-z0-9_.\\-]{0,62}";
  const output = node("div");
  const actions = node("div", undefined, "actions");
  const submit = node("button","Prepare proposal","primary");
  actions.append(button("Close", () => dialog.close()),submit);
  form.append(label,node("small","Start with a letter or digit. Use letters, digits, dots, underscores or hyphens."),output,actions);
  dialog.append(title,node("p",graph.name + " · " + Object.keys(graph.nodes).length + " nodes"),
    node("p","This draft requires independent approval and trusted runtime bindings. Nothing will be deployed."),form);
  el.append(dialog);
  dialog.onclose = () => dialog.remove();
  version.oninput = () => output.replaceChildren();
  form.onsubmit = async event => {
    event.preventDefault();
    const pending = status("Checking the definition…");
    output.replaceChildren(pending);
    try {
      const result = await request({op:"prepare", text, version:version.value});
      if (!pending.isConnected) return;
      const manifest = JSON.parse(result.manifest);
      pending.textContent = [manifest.tenant,manifest.workspace,"Policy " + manifest.policy].join(" · ");
      const download = button("Download proposal", () => {
        const link = node("a");
        link.href = URL.createObjectURL(new Blob([JSON.stringify(result)],{type:"application/json"}));
        link.download = "workflow-proposal.json";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href),1000);
      });
      output.append(line("SHA-256",result.sha256,download));
      if (submissions) {
        const notice = status("Disposable lab only. Approval runs fixed offline handlers.");
        const send = button("Submit to lab", async () => {
          send.disabled = version.disabled = submit.disabled = true;
          notice.textContent = "Submitting…";
          try {
            const saved = await submissions({op:"submit",text,version:manifest.version,sha256:result.sha256});
            refreshQueue?.();
            notice.textContent = saved.state === "pending" ? "Submitted for independent review." :
              "Already recorded · " + saved.state;
          } catch (error) {
            notice.textContent = error.message === "409" ?
              "Release conflict, changed policy or full queue. Check Submissions." :
              "Submission unconfirmed. Check Submissions before trying again.";
          } finally {
            version.disabled = submit.disabled = false;
          }
        });
        output.append(notice,send);
      }
    } catch {
      pending.textContent = "Proposal unavailable. Check your release version and try again.";
    }
  };
  dialog.showModal();
}

function choice(title, options) {
  const label = node("label", title, "pad");
  const select = node("select");
  for (const value of options) select.add(new Option(value.replaceAll("_"," "), value));
  label.append(select);
  return [label,select];
}

// Reuse the panel's exact snapshot, including after a confirmed lab change.
function snapshot(el, api, path, render, area = node("div")) {
  if (render) el.append(area);
  return async () => {
    area.replaceChildren();
    const report = await api(path);
    if (report && render && area.isConnected) area.append(render(report));
    return report;
  };
}

function credentials(report) {
  const box = panel("Credential review", "Inspect reported bindings without revealing values or contacting providers.");
  const [label,select] = choice("Credential filter", ["All bindings","Missing or unknown","OAuth"]);
  const rows = node("div");
  const count = status("");
  box.append(label,count,rows);
  select.onchange = () => {
    const matches = report.operations.filter(({credential:c}) => !select.selectedIndex ||
      (select.selectedIndex === 1 ? !c || c.kind === "missing" : c?.kind === "oauth"));
    count.textContent = matches.length + " of " + report.operations.length + " reported bindings";
    rows.replaceChildren(...matches.map(({operation,credential:c}) => {
      let note = !c ? "Check host metadata" : c.kind === "missing" ? "Binding missing" : "Verify custody with the host";
      if (c?.kind === "oauth") note = c.expires_at == null ? "Expiry unknown" :
        c.expires_at * 1000 <= Date.now() ? "Expired" : "Expires " + new Date(c.expires_at*1000).toLocaleString();
      return line(operation,c?.kind || "Unknown",node("span",note));
    }));
  };
  select.onchange();
  return box;
}

function runtime(report) {
  const box = panel("Runtime inspection", "Filter the reported operations by attachment, availability or current activity.");
  const [label,select] = choice("Runtime filter", ["Attached here","Remote only","Disabled","In flight"]);
  const rows = node("div");
  box.append(label,rows);
  select.onchange = () => {
    const matches = report.operations.filter(op =>
      [op.attached,!op.attached,!op.enabled,op.in_flight > 0][select.selectedIndex]);
    rows.replaceChildren(status(matches.length + " of " + report.operations.length + " reported operations"),
      ...matches.map(op => line(op.operation,op.condition,node("span",op.in_flight + " in flight"),
        node("span", "Circuit " + op.circuit.replaceAll("_"," ")))));
  };
  select.onchange();
  return box;
}

function benchmark(report) {
  const box = panel("Quality target", "Check scored events in the current 15-minute window against a local target.");
  const [label,target] = field("Minimum mean quality (%)","number");
  label.className = "pad";
  Object.assign(target,{min:"0",max:"100",step:"0.01",required:true});
  const [group,select] = choice("Group results by", ["Agent","Workflow"]);
  const rows = node("div");
  box.append(group,label,rows);
  target.oninput = select.onchange = () => {
    if (!target.validity.valid) return rows.replaceChildren(status("Enter a target from 0 to 100 with up to two decimal places."));
    const items = report[select.value.toLowerCase()];
    const cutoff = Math.round(target.valueAsNumber * 100);
    rows.replaceChildren(status(report.current.partial ? "Incomplete window. Targets cannot be assessed." :
      items.length + " groups shown · Missing scores are excluded."));
    for (const {name,current} of items) {
      const score = current?.quality_bp;
      const verdict = score == null || report.current.partial ? "Unassessed" :
        score < cutoff ? "Below target" : "Meets target";
      rows.append(line(name,score == null ? "No score" : (score/100).toFixed(2) + "% · " +
        current.scored + " of " + current.count + " scored",node("b",verdict)));
    }
  };
  target.oninput();
  return box;
}
