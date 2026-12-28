// Drafts live only in this view. Switching patterns preserves the inactive fields.
export function mountRoutes(el, request, prepare) {
  const input = '<input maxlength="63" required autocomplete="off" aria-describedby="routes-help routes-status">';
  el.innerHTML = `
    <div class="routes split">
      <section class="panel">
        <div class="head"><div>
          <h2>Workflow routes</h2>
          <p id="routes-help">Start names with a letter or digit. Use up to 63 English letters, digits, dots, hyphens or underscores.</p>
        </div></div>
        <div class="pad">
          <div class="route-row">
            <label>Workflow name${input}</label>
            <label>Routing pattern<select>
              <option value="conditional">Conditional</option>
              <option value="parallel">Parallel fork and join</option>
            </select></label>
          </div>
          <div class="route-row">
            <label>Entry node${input}</label>
            <label>Selector key${input}</label>
          </div>
          <ol aria-label="Paths"></ol>
          <label hidden>Join node${input}</label>
          <div class="actions">
            <button type="button">Add path</button>
            <button type="button" hidden>Undo removal</button>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="head"><h2>Path preview</h2></div>
        <div class="pad">
          <p class="route-description"></p>
          <div class="route-map"></div>
          <div class="actions">
            <button type="button" class="primary">Validate routes</button>
            <button type="button" disabled>Prepare for review</button>
          </div>
          <p id="routes-status" role="status">Validate the draft before preparing it for review.</p>
          <small>Version 1 · No handlers run. Leaving this view discards the draft.</small>
        </div>
      </section>
    </div>`;
  const view = el.querySelector(".routes");
  const [name, entry, selector, join] = view.querySelectorAll("input");
  const [add, undo, validate, review] = view.querySelectorAll("button");
  const pattern = view.querySelector("select");
  const list = view.querySelector("ol");
  const status = view.querySelector("#routes-status");
  const map = view.querySelector(".route-map");
  const parallel = () => pattern.value === "parallel";
  name.value = "invoice";
  entry.value = "classify";
  selector.value = "decision";
  join.value = "finish";
  let revision = 0;
  let validated;

  function paths() {
    return Array.from(list.children, row => Array.from(row.querySelectorAll("input")));
  }

  function preview() {
    const show = field => field.value || "(unnamed)";
    const start = document.createElement("strong");
    start.textContent = parallel() ? `Fork at ${show(entry)}` : `${show(entry)} writes ${show(selector)}`;
    const branches = document.createElement("ul");
    for (const [key, target] of paths()) {
      const branch = document.createElement("li");
      branch.textContent = parallel() ? show(target) : `${show(key)} → ${show(target)}`;
      branches.append(branch);
    }
    const end = document.createElement("strong");
    end.textContent = parallel() ? `Join at ${show(join)} → End` : "End";
    map.replaceChildren(start, branches, end);
  }

  const overLimit = () => parallel() && list.children.length > 8;
  const limitNotice = "Parallel workflows support up to 8 branches. Remove extra paths or switch back to conditional.";

  function changed() {
    revision++;
    validated = undefined;
    review.disabled = true;
    status.textContent = overLimit() ? limitNotice : "Draft changed. Validate again before review.";
    for (const field of view.querySelectorAll("[aria-invalid]")) field.removeAttribute("aria-invalid");
    preview();
  }

  function layout() {
    selector.parentElement.hidden = parallel();
    join.parentElement.hidden = !parallel();
    view.querySelector(".route-description").textContent = parallel()
      ? "Run 2 to 8 paths together and wait for every branch before joining."
      : "Follow the path that matches the selector value.";
    add.disabled = list.children.length >= (parallel() ? 8 : 62);
    Array.from(list.children).forEach((row, i) => {
      const [key, node] = row.querySelectorAll("label");
      key.hidden = parallel();
      key.firstChild.textContent = `Value ${i + 1}`;
      node.firstChild.textContent = `Node ${i + 1}`;
      const remove = row.querySelector("button");
      remove.disabled = list.children.length <= 2;
      remove.setAttribute("aria-label", `Remove path ${i + 1}`);
    });
  }

  function append(value, node) {
    const row = document.createElement("li");
    row.className = "route-row";
    row.innerHTML = `<label>Value${input}</label><label>Node${input}</label><button type="button">Remove</button>`;
    const [key, target] = row.querySelectorAll("input");
    key.value = value;
    target.value = node;
    row.querySelector("button").onclick = () => {
      const next = row.nextElementSibling;
      row.remove();
      layout();
      changed();
      undo.hidden = false;
      undo.onclick = () => {
        list.insertBefore(row, next);
        undo.hidden = true;
        layout();
        changed();
        target.focus();
      };
      undo.focus();
    };
    list.append(row);
    layout();
    return parallel() ? target : key;
  }

  append("approved", "verify");
  append("flagged", "review");
  preview();
  view.oninput = () => {
    layout();
    changed();
  };
  add.onclick = () => {
    undo.hidden = true;
    const field = append("", "");
    changed();
    field.focus();
  };

  function definition() {
    if (overLimit()) {
      status.textContent = limitNotice;
      pattern.focus();
      return null;
    }
    const rows = paths();
    const keys = rows.map(([key]) => key);
    const nodes = [entry, ...rows.map(([, node]) => node)];
    if (parallel()) nodes.push(join);
    const groups = [[name], nodes];
    if (!parallel()) groups.push([selector], keys);
    for (const group of groups) {
      const seen = new Set();
      for (const field of group) {
        const duplicate = seen.has(field.value);
        if (duplicate || !/^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$/.test(field.value)) {
          status.textContent = duplicate
            ? "Give each node a unique name and each path a unique value."
            : "Enter a valid name starting with a letter or digit.";
          field.setAttribute("aria-invalid", "true");
          field.focus();
          return;
        }
        seen.add(field.value);
      }
    }
    const key = selector.value;
    const branches = rows.map(([, node]) => node.value);
    const routing = parallel()
      ? { fork: branches, join: join.value }
      : { writes: [key], select: key, routes: Object.fromEntries(rows.map(([k, n]) => [k.value, n.value])) };
    const graph = { [entry.value]: routing };
    for (const branch of branches) graph[branch] = parallel() ? {} : { next: "__end__" };
    if (parallel()) graph[join.value] = { next: "__end__" };
    return JSON.stringify({
      version: 1, name: name.value, state: parallel() ? {} : { [key]: "string" },
      inputs: [], entry: entry.value, nodes: graph,
    }, null, 2);
  }

  validate.onclick = async () => {
    const text = definition();
    if (!text) return;
    const pending = revision;
    validate.disabled = review.disabled = true;
    status.textContent = "Validating routes…";
    try {
      const result = await request({ op: "graph", text });
      if (pending !== revision || !view.isConnected) return;
      if (result.valid !== true || result.error) {
        status.textContent = result.error || "Validation unavailable. Try again.";
        return;
      }
      validated = text;
      review.disabled = false;
      status.textContent = `Valid workflow · ${result.nodes} nodes`;
    } catch {
      if (pending === revision) status.textContent = "Validation unavailable. Your draft is intact. Try again.";
    } finally {
      validate.disabled = false;
    }
  };
  review.onclick = () => {
    if (validated && !review.disabled) prepare(validated);
  };
}
