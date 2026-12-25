import { History } from "./history.js";
import { mountPanel } from "./panel.js";
import type { Workflow, Status, Assessment } from "./trace-types.js";

const history = new History();
const root = document.getElementById("observe");
let refresh: (() => void) | undefined;

function unavailable() {
  history.clear();
  if (root) root.textContent = "Trace history unavailable. Reload to restart Observe.";
  refresh = undefined;
}

try {
  if (root)
    refresh = mountPanel(
      root,
      () => history.snapshot(),
      () => history.clear(),
    );
} catch {
  unavailable();
}

export function forget() {
  history.clear();
  try {
    refresh?.();
  } catch {
    unavailable();
  }
}
window.addEventListener("pagehide", forget);

// The assessment runs synchronously. Only the projected fields survive settlement.
export function observe(workflow: Workflow) {
  const finish = refresh && history.begin(workflow);
  return (status: Status, assess?: () => Assessment, id?: string) => {
    try {
      if (!refresh || !finish) return;
      finish(status, assess?.(), id);
      refresh();
    } catch {
      unavailable();
    }
  };
}

export function failure(error: unknown, signal?: AbortSignal) {
  if (signal?.aborted) return "cancelled";
  return error instanceof DOMException && error.name === "TimeoutError" ? "timeout" : "failed";
}
