import type { Report, Trace } from "./trace-types.js";

function element<K extends keyof HTMLElementTagNameMap>(tag: K, text = "", id = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  if (id) node.id = id;
  return node;
}

function button(text: string, action: () => void, id = "") {
  const node = element("button", text, id);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}

function elapsed(ms: number | null) {
  return ms === null ? "—" : `${ms.toLocaleString()} ms`;
}

function metrics(m: Report["metrics"]) {
  const list = element("dl");
  for (const [label, value] of [
    ["Failed or timed out", m.failures],
    ["Cancelled", m.cancelled],
    ["Evaluated", m.evaluated],
    ["Mismatches", m.mismatches],
    ["P50", elapsed(m.p50Ms)],
    ["P95", elapsed(m.p95Ms)],
  ] as const) {
    const item = element("div");
    item.append(element("dt", label), element("dd", String(value)));
    list.append(item);
  }
  return list;
}

function inspect(traces: Trace[]) {
  const view = element("div", "", "observe-view");
  const runs = element("div", "", "observe-runs");
  const detail = element("div", "", "observe-trace");
  detail.setAttribute("aria-live", "polite");

  function select(trace: Trace, row: HTMLButtonElement) {
    runs.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
    row.setAttribute("aria-pressed", "true");
    detail.replaceChildren(
      element("h3", `${trace.workflow} · ${trace.status} · ${trace.grade}`),
      element("code", trace.id),
      element(
        "p",
        `Started ${new Date(trace.startedMs).toLocaleString()} · ${elapsed(trace.durationMs)}`,
      ),
    );
    for (const span of trace.spans) {
      const item = element("div");
      item.append(
        element("b", span.agent),
        element("span", span.grade),
        element("span", elapsed(span.durationMs)),
      );
      detail.append(item);
    }
    if (!trace.spans.length) detail.append(element("p", "No agent details available."));
  }

  for (const trace of traces) {
    const row = button(trace.workflow, () => select(trace, row));
    row.append(element("span", trace.status), element("code", trace.id.slice(0, 8)));
    row.setAttribute("aria-pressed", "false");
    runs.append(row);
    if (trace === traces[0]) select(trace, row);
  }
  view.append(runs, detail);
  return view;
}

function download(report: Report) {
  const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
  const link = element("a");
  link.download = "maple-web-observe.json";
  link.href = URL.createObjectURL(blob);
  try {
    link.click();
  } finally {
    setTimeout(() => URL.revokeObjectURL(link.href), 0);
  }
}

/** Mount once per page. Refresh after each terminal attempt or history reset. */
export function mountPanel(
  root: HTMLElement,
  read: () => Report,
  clear: () => void,
): () => void {
  const panel = element("details");
  const toggle = element("summary", "MAPLE Observe · ", "observe-toggle");
  const count = element("span", "", "observe-count");
  const units = element("span");
  toggle.append(count, units);
  const body = element("div");
  const notice = element("p");
  notice.setAttribute("role", "status");
  const actions = element("div", "", "observe-actions");
  const save = button(
    "Download JSON",
    () => {
      try {
        download(read());
        notice.textContent = "";
      } catch {
        notice.textContent = "Couldn’t start the download. Try again.";
      }
    },
    "observe-export",
  );
  const reset = button(
    "Clear history",
    () => {
      clear();
      refresh();
      toggle.focus();
    },
    "observe-clear",
  );
  actions.append(save, reset);
  panel.append(
    toggle,
    element(
      "p",
      "Last 50 runs on this page, newest first. Downloads include trace IDs and timing. A dash means timing is unavailable.",
    ),
    body,
    actions,
    notice,
  );
  root.replaceChildren(panel);

  function refresh() {
    const { metrics: totals, traces } = read();
    count.textContent = String(totals.total);
    units.textContent = totals.total === 1 ? " run" : " runs";
    notice.textContent = "";
    save.disabled = reset.disabled = !traces.length;
    body.replaceChildren(
      ...(traces.length
        ? [metrics(totals), inspect(traces)]
        : [element("p", "No traces yet. Run a workflow to see its checks and timing.")]),
    );
  }
  refresh();
  return refresh;
}
