import { createCanvas } from "/designer/canvas.js";

function el(tag, text, cls) {
  const item = document.createElement(tag);
  if (text) item.textContent = text;
  if (cls) item.className = cls;
  return item;
}
function button(label, click, cls) {
  const item = el("button", label, cls);
  item.type = "button";
  item.onclick = click;
  return item;
}
function bar(...children) {
  const row = el("div", "", "thread-bar");
  row.append(...children);
  return row;
}
function label(thread) {
  return (
    "Thread " + thread.id + " · v" + thread.version + " · " + thread.status
  );
}

export function threads({
  root,
  transport,
  version,
  doc,
  read,
  samples,
  fixtures,
}) {
  const dialog = el("dialog");
  dialog.id = "thread-dialog";
  dialog.setAttribute("aria-label", "Threads");
  const body = el("div"),
    notice = el("output"),
    error = el("div");
  error.setAttribute("role", "alert");
  const refresh = button("Refresh threads", () => perform(list));
  dialog.append(
    bar(
      el("h2", "Threads"),
      refresh,
      button("Close", () => dialog.close()),
    ),
    notice,
    error,
    body,
  );
  root.append(dialog);
  dialog.showModal();
  dialog.onclose = () => dialog.remove();
  const active = () => dialog.open && dialog.isConnected;
  let busy = false,
    playing = false;
  async function perform(task) {
    if (busy || !active()) return;
    const origin = root.activeElement;
    busy = true;
    refresh.disabled = true;
    error.textContent = "";
    notice.textContent = "Checking project…";
    body.inert = true;
    try {
      await task();
    } catch (e) {
      error.textContent = e.message;
      error.scrollIntoView({ block: "nearest" });
    } finally {
      playing = busy = refresh.disabled = body.inert = false;
      pause.hidden = true;
      if (active() && (!root.activeElement || root.activeElement === dialog)) {
        const target =
          origin?.isConnected && origin !== dialog
            ? origin
            : body.querySelector("button:not([hidden])");
        (target ?? refresh).focus({ preventScroll: true });
      }
      notice.textContent = read
        ? "Reviewer · Checkpoint metadata only"
        : "Synthetic data only · One unit per start, step or fork · " +
          root.getElementById("graph-meter").textContent;
    }
  }
  const pause = button(
    "Pause",
    () => {
      playing = false;
      notice.textContent = "Pausing after this checkpoint…";
    },
    "primary",
  );
  pause.hidden = true;
  refresh.before(pause);

  async function list() {
    const { threads, agents } = await transport("threads");
    if (!active()) return;
    const recent = el("div", "", "thread-list");
    recent.append(el("h3", "Recent threads"));
    if (!threads.length) recent.append(el("p", "No threads saved yet."));
    for (const t of threads)
      recent.append(
        button(label(t) + " · #" + t.cursor, () =>
          perform(async () => {
            const detail = await transport("thread", { id: t.id });
            if (!active()) return;
            const saved = await transport("get", {
              version: detail.thread.version,
            });
            inspect(detail, saved.document);
          }),
        ),
      );
    if (read || !version) {
      body.replaceChildren(recent);
      if (!read)
        body.prepend(
          el("p", "Save this graph version before starting a thread."),
        );
      return;
    }
    const { versions } = await transport("list");
    dialog.classList.remove("thread-wide");
    const grid = el("div", "", "thread-grid");
    grid.append(setup(versions, agents), recent);
    body.replaceChildren(grid);
  }

  function setup(versions, agents) {
    const form = el("div"),
      graph = doc.graph;
    form.append(
      el("h3", "New thread · " + graph.name + " v" + version),
      el(
        "p",
        "Fixture values stay in this project for recovery. Use synthetic inputs and offline calls only.",
      ),
    );
    const { inputs, outputs } = samples(graph);
    const collect = fixtures(form, graph, inputs, outputs, false);
    const bindings = new Map();
    const branches = new Set(
      Object.values(graph.nodes).flatMap((n) => n.fork ?? []),
    );
    for (const [task, node] of Object.entries(graph.nodes)) {
      if (!node.next || branches.has(task) || doc.effects.includes(task))
        continue;
      const writes = node.writes ?? [];
      const select = el("select"),
        wrap = el("label", "Bind " + task),
        extra = el("div");
      select.add(new Option("Use fixtures", ""));
      for (const v of versions)
        if (v.id !== version)
          select.add(
            new Option("Graph · " + v.name + " v" + v.id, "graph:" + v.id),
          );
      if (
        !writes.length ||
        (writes.length === 1 && graph.state[writes[0]] === "string")
      )
        agents.forEach((a, i) =>
          select.add(
            new Option(
              "Offline agent · " + a.name + " v" + a.version,
              "agent:" + i,
            ),
          ),
        );
      if (select.length === 1) continue;
      wrap.append(select);
      form.append(wrap, extra);
      const output = [...form.querySelectorAll(":scope > fieldset")].find(
        (b) => b.dataset.task === task,
      );
      select.onchange = () =>
        perform(async () => {
          extra.replaceChildren();
          bindings.delete(task);
          if (output) output.hidden = !!select.value;
          if (!select.value) return;
          const [kind, index] = select.value.split(":");
          if (kind === "agent") {
            const { id, version } = agents[index];
            const topic = el("input"),
              field = el("label", "Synthetic topic");
            topic.required = true;
            topic.maxLength = 128;
            field.append(topic);
            extra.append(field);
            bindings.set(task, () => {
              if (!topic.value.trim()) throw Error("Enter a synthetic topic.");
              return { kind, id, version, topic: topic.value.trim() };
            });
            return;
          }
          try {
            const {
              document: { graph: child },
            } = await transport("get", { version: +index });
            for (const key of [...child.inputs, ...writes])
              if (
                !Object.hasOwn(child.state, key) ||
                child.state[key] !== graph.state[key]
              )
                throw Error(
                  "Choose a graph with a matching " + key + " field.",
                );
            extra.append(
              el(
                "p",
                "Inputs · " +
                  (child.inputs.join(", ") || "None") +
                  " → Returns · " +
                  (writes.join(", ") || "None"),
              ),
            );
            const readChild = fixtures(
              extra,
              child,
              {},
              samples(child).outputs,
              false,
            );
            bindings.set(task, () => ({
              kind,
              version: +index,
              outputs: readChild().outputs,
            }));
          } catch (e) {
            select.value = "";
            if (output) output.hidden = false;
            throw e;
          }
        });
    }
    const key = crypto.randomUUID();
    form.append(
      button(
        "Start thread",
        () =>
          perform(async () => {
            const data = structuredClone(collect());
            data.bindings = Object.create(null);
            for (const [task, binding] of bindings) {
              delete data.outputs[task];
              data.bindings[task] = binding();
            }
            inspect(await transport("start", { key, version, ...data }), doc);
          }),
        "primary",
      ),
    );
    return form;
  }

  function inspect(detail, pinned) {
    if (!active()) return;
    dialog.classList.add("thread-wide");
    const grid = el("div", "", "thread-grid"),
      board = el("div"),
      panel = el("div");
    const map = el("div", "", "thread-map"),
      meta = el("div"),
      heading = el("h3");
    const selected = el("output"),
      picker = el("select"),
      progress = el("output");
    picker.setAttribute("aria-label", "Thread checkpoint");
    const breaks = new Set();
    const stops = el("div", "", "thread-stops");
    const scope = el("p");
    const trace = el("div", "", "thread-trace");
    const location = () =>
      detail.events.find((e) => e.cursor === +picker.value);
    let childVersion = null;
    async function displayChild(version) {
      const next = version
        ? (await transport("get", { version })).document
        : null;
      if (!active()) return;
      child = next;
      childVersion = version;
      canvas.render(child ?? pinned, null, true);
      canvas.fit();
      selected.replaceChildren();
      show();
    }
    let child = null,
      stale = false;
    const switchGraph = button("View child graph", () =>
      perform(() => displayChild(child ? null : location().childVersion)),
    );
    function path(name) {
      return child ? location().next.split("/")[0] + "/" + name : name;
    }
    function select(name) {
      const key = path(name);
      const node = (child ?? pinned).graph.nodes[name];
      const calls = detail.events.filter(
        (e) =>
          e.cursor <= +picker.value &&
          (child
            ? e.childVersion === childVersion &&
              e.next?.split("/")[0] === key.split("/")[0]
            : !e.childVersion) &&
          e.nodes.includes(name),
      );
      selected.textContent =
        key +
        " · " +
        (!child && Object.hasOwn(detail.bindings, name)
          ? detail.bindings[name]
          : "Fixture") +
        " · Declared writes · " +
        (node.writes?.join(", ") || "None") +
        " · Executed at " +
        (calls.map((e) => "#" + e.cursor).join(", ") || "no checkpoint yet");
      if (!read) {
        const toggle = button(
          breaks.has(key) ? "Remove breakpoint" : "Set breakpoint",
          () => {
            if (breaks.has(key)) breaks.delete(key);
            else breaks.add(key);
            show();
            select(name);
            selected.querySelector("button").focus();
          },
        );
        selected.append(toggle);
      }
    }
    const canvas = createCanvas(map, { select });
    board.append(
      scope,
      map,
      bar(
        button("Zoom out", () => canvas.zoom(1 / 1.2)),
        button("Fit", () => canvas.fit()),
        button("Zoom in", () => canvas.zoom(1.2)),
        switchGraph,
      ),
      selected,
      stops,
    );
    const fork = button("Fork checkpoint", () =>
      perform(async () => {
        const { id, cursor } = detail.thread;
        fork.disabled = true;
        inspect(
          await transport("branch", {
            id,
            cursor,
            at: +picker.value,
            key: crypto.randomUUID(),
          }),
          pinned,
        );
      }),
    );
    function show() {
      const event = detail.events.find((e) => e.cursor === +picker.value);
      const nested = event.childVersion;
      scope.textContent =
        pinned.graph.name +
        " v" +
        detail.thread.version +
        (child
          ? " → " +
            event.next.split("/")[0] +
            " → " +
            child.graph.name +
            " v" +
            nested
          : "");
      stops.textContent = read
        ? ""
        : breaks.size
          ? "Break before · " + [...breaks].join(", ")
          : "Select a node to set a breakpoint for this session.";
      for (const n of map.querySelectorAll(".flow-node")) {
        const stopped = breaks.has(path(n.dataset.name));
        n.classList.toggle("has-breakpoint", stopped);
        n.title = n.dataset.name + (stopped ? " · Breakpoint" : "");
      }
      trace.replaceChildren();
      for (const older of detail.events) {
        const item = button(
          "#" +
            older.cursor +
            " · " +
            (older.childVersion ? "v" + older.childVersion + " · " : "") +
            (older.nodes.join(" + ") || older.status) +
            " → " +
            (older.next ?? "End"),
          () => {
            picker.value = String(older.cursor);
            changeCheckpoint();
            picker.focus();
          },
        );
        item.setAttribute(
          "aria-current",
          String(older.cursor === event.cursor),
        );
        trace.append(item);
      }
      switchGraph.hidden = !nested;
      switchGraph.textContent = child
        ? "View parent graph"
        : "View child graph v" + nested;
      const history = detail.events.filter((e) => e.cursor <= event.cursor);
      // Child paths may share edge names with the parent. Only paint events
      // belonging to this invocation, up to the selected checkpoint.
      const start = history.findLastIndex((e) => !e.childVersion);
      const traversed = new Set(
        (child
          ? history.slice(start + 1)
          : history.filter((e) => !e.childVersion)
        ).flatMap((e) => e.edges),
      );
      const historical = event.cursor !== detail.thread.cursor;
      actions.hidden =
        stale ||
        historical ||
        read ||
        !["running", "interrupted"].includes(detail.thread.status);
      latest.hidden = !historical;
      for (const path of map.querySelectorAll("path[data-edge]"))
        path.classList.toggle("visited", traversed.has(path.dataset.edge));
      for (const node of map.querySelectorAll(".flow-node"))
        node.classList.toggle(
          "checkpoint-next",
          node.dataset.name === event.next?.split("/")[child ? 1 : 0],
        );
      fork.hidden = event.status !== "running";
      meta.replaceChildren();
      for (const [title, value] of [
        ["Next", event.next ?? "End"],
        ["Nodes", event.nodes.join(", ")],
        ["Writes", event.writes.join(", ")],
        ["Edges", event.edges.join(", ")],
        ["Calls", event.calls.join(" · ")],
      ])
        meta.append(el("b", title), el("span", value || "None"));
    }
    function changeCheckpoint() {
      if (child && childVersion !== location().childVersion) {
        childVersion = child = null;
        canvas.render(pinned, null, true);
        canvas.fit();
      }
      selected.textContent = "";
      show();
    }
    picker.onchange = changeCheckpoint;
    const latest = button("Return to latest", () => {
      picker.value = String(detail.thread.cursor);
      changeCheckpoint();
      picker.focus();
    });
    const step = button("Step", () => advance(false, false));
    const run = button("Run", () => advance(true, false), "primary");
    const approve = button(
      "Approve and resume",
      () => advance(false, true),
      "primary",
    );
    const into = button("Step into", () => advance(false, false, "into"));
    const over = button("Step over", () => advance(true, false, "over"));
    const out = button("Step out", () => advance(true, false, "out"));
    const actions = bar(step, into, over, out, run, approve);
    function advance(auto, approval, mode) {
      perform(async () => {
        playing = auto;
        pause.hidden = !playing;
        if (playing) pause.focus();
        try {
          do {
            const { id, cursor } = detail.thread;
            const result = await transport("advance", {
              id,
              cursor,
              approve: approval,
            });
            if (!active()) return;
            detail = result;
            render();
            const { next, status } = detail.thread;
            if (mode === "into" && location().childVersion && !child) {
              await displayChild(location().childVersion);
            }
            if (!playing || status !== "running") break;
            if (breaks.has(next)) {
              progress.textContent += " · Breakpoint reached";
              break;
            }
            if ((mode === "over" || mode === "out") && !location().childVersion)
              break;
            await new Promise((resolve) => setTimeout(resolve, 350));
          } while (playing && active());
        } catch (e) {
          stale = actions.hidden = fork.disabled = true;
          throw Error(e.message + " Refresh threads before continuing.");
        } finally {
          if (active()) {
            body.inert = false;
            (actions.hidden
              ? refresh
              : approve.hidden
                ? auto
                  ? run
                  : step
                : approve
            ).focus();
          }
        }
      });
    }
    const state = el("details"),
      values = el("pre");
    state.append(el("summary", "Latest synthetic state"), values);
    const timeline = el("details");
    timeline.append(el("summary", "Execution trace"), trace);
    panel.append(el("h3", "Checkpoint history"), picker, meta, timeline);
    if (!read) panel.append(fork, state);
    for (const [task, call] of Object.entries(detail.bindings))
      panel.append(el("p", task + " → " + call));
    grid.append(board, panel);
    body.replaceChildren(bar(heading, actions, latest), progress, grid);
    canvas.render(pinned, null, true);
    canvas.fit();
    function render() {
      const t = detail.thread;
      heading.textContent =
        label(t) + (t.parent ? " · From thread " + t.parent : "");
      progress.textContent =
        "Checkpoint " +
        t.cursor +
        " · " +
        (t.status === "interrupted"
          ? "Waiting for synthetic approval"
          : t.next
            ? "Next · " + t.next
            : t.status);
      progress.dataset.status = t.status;

      step.hidden = run.hidden = t.status !== "running";
      approve.hidden = t.status !== "interrupted";
      picker.replaceChildren(
        ...detail.events.map(
          (e) =>
            new Option(
              "#" + e.cursor + " · Step " + e.step + " · " + e.status,
              String(e.cursor),
            ),
        ),
      );
      picker.value = String(t.cursor);
      const nested = location().childVersion;
      const bound =
        Object.hasOwn(detail.bindings, t.next) &&
        detail.bindings[t.next].startsWith("graph v");
      into.hidden = over.hidden = step.hidden || !!nested || !bound;
      out.hidden = step.hidden || !nested;
      if (!read) values.textContent = JSON.stringify(detail.state, null, 2);
      changeCheckpoint();
    }
    render();
    dialog.scrollTop = 0;
  }
  perform(list);
}
