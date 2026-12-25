import { capture, apply } from "./demo.js";
import { preview, receipt } from "./policy.js";

const messages = {
  verified: "Comparison verified. Check the result on the demo.",
  unknown:
    "Result unverified. The limits may have changed. Inspect the demo before continuing.",
  refused: "Change refused. Check the offline comparison and preview again.",
  expired: "Preview expired. Preview again to continue.",
  cancelled: "Cancelled. No limits changed.",
};

async function bounded<T>(operation: Promise<T>, ms: number) {
  let timer: number | undefined;
  try {
    return await Promise.race([
      operation,
      new Promise<never>((_, reject) => {
        timer = window.setTimeout(() => reject(new Error("Timeout")), ms);
      }),
    ]);
  } finally {
    clearTimeout(timer);
  }
}

export function bindControls(read: HTMLButtonElement, status: HTMLElement, list: HTMLElement) {
  const amount = document.querySelector<HTMLInputElement>("#amount")!;
  const days = document.querySelector<HTMLInputElement>("#deadline")!;
  const start = document.querySelector<HTMLButtonElement>("#preview")!;
  const accept = document.querySelector<HTMLButtonElement>("#apply")!;
  const deny = document.querySelector<HTMLButtonElement>("#deny")!;
  const review = document.getElementById("review")!;
  const proposal = document.getElementById("proposal")!;
  const feedback = document.getElementById("feedback")!;
  const result = document.getElementById("result")!;
  const record = document.getElementById("receipt")!;
  const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
  let pending: ReturnType<typeof preview> | undefined;
  let timer: number | undefined;
  let revision = 0;
  let inputs = "";
  const values = () => JSON.stringify([amount.value, days.value]);
  function clear() {
    revision++;
    clearTimeout(timer);
    pending?.cancel();
    pending = undefined;
    review.hidden = result.hidden = true;
    start.hidden = false;
    proposal.textContent = feedback.textContent = record.textContent = "";
    inputs = "";
  }
  function lock(busy: boolean) {
    read.disabled = start.disabled = amount.disabled = days.disabled = busy;
  }
  async function finish(id: string, outcome: keyof typeof messages) {
    clear();
    const current = revision;
    lock(false);
    feedback.textContent = messages[outcome];
    try {
      const data = await receipt(id, outcome);
      if (current !== revision) return;
      record.textContent = JSON.stringify(data);
      result.hidden = false;
    } catch {
      if (current === revision) feedback.textContent += " Receipt unavailable.";
    }
  }
  for (const field of [amount, days]) field.addEventListener("input", clear);
  window.addEventListener("pagehide", () => {
    clear();
    lock(false);
    amount.value = days.value = "";
    list.replaceChildren();
    status.textContent = "";
  });
  start.addEventListener("click", async (event) => {
    if (!event.isTrusted || start.disabled || pending) return;
    clear();
    const current = revision;
    list.replaceChildren();
    status.textContent = "";
    lock(true);
    feedback.textContent = "Checking the offline comparison…";
    try {
      const snapshot = await bounded(
        capture(() => current === revision),
        5000,
      );
      if (current !== revision) return;
      const plan = preview(snapshot, amount.value, days.value);
      const winner =
        plan.winner === null ? "No match" : JSON.parse(snapshot.offers)[plan.winner].name;
      proposal.textContent = [
        "Budget   " +
          money.format(snapshot.budgetCents / 100) +
          " → " +
          money.format(plan.budgetCents / 100),
        "Delivery (days)   " + snapshot.maxDays + " → " + plan.maxDays,
        "Predicted result   " + winner,
        "Confirm once within 30 seconds.",
      ].join("\n");
      pending = plan;
      inputs = values();
      timer = window.setTimeout(
        () => void finish(plan.id, "expired"),
        Math.max(0, plan.expiresAt - Date.now()),
      );
      start.hidden = true;
      review.hidden = false;
      feedback.textContent = "";
      deny.focus();
    } catch {
      if (current === revision) {
        clear();
        feedback.textContent =
          "Run the offline demo first. Change at least one limit. Enter $0.01–$1,000,000 without commas and 1–365 whole days.";
      }
    } finally {
      lock(false);
    }
  });
  deny.addEventListener("click", (event) => {
    if (event.isTrusted && pending) void finish(pending.id, "cancelled");
  });
  accept.addEventListener("click", async (event) => {
    if (!event.isTrusted || !pending) return;
    const plan = pending;
    if (values() !== inputs) return finish(plan.id, "refused");
    let permit;
    try {
      permit = plan.take();
    } catch {
      return finish(plan.id, "expired");
    }
    clear();
    const current = revision;
    lock(true);
    feedback.textContent = "Checking the new comparison…";
    const outcome = await bounded(
      apply(permit, () => current === revision),
      8000,
    ).catch(() => "unknown" as const);
    if (current === revision) await finish(plan.id, outcome);
  });
  return {
    startRead() {
      clear();
      start.disabled = true;
    },
    endRead() {
      start.disabled = false;
    },
  };
}
