import type { Snapshot, Permit } from "./policy.js";

type Outcome = "verified" | "refused" | "unknown";
type Page = Omit<Snapshot, "tabId" | "documentId">;
type Action = { permit: Permit; started: number; deadline: number };

declare const chrome: {
  tabs: {
    query(filter: {
      active: true;
      currentWindow: true;
    }): Promise<{ id?: number; url?: string; pendingUrl?: string }[]>;
  };
  scripting: {
    executeScript(details: {
      target: { tabId: number } & ({ frameIds: [0] } | { documentIds: [string] });
      world: "ISOLATED";
      func: typeof compareDemo;
      args: [string, Action | null];
    }): Promise<{ frameId: number; documentId: string; result?: Page | Outcome }[]>;
  };
};

const demo = "http://127.0.0.1:4173/";

async function activeDemo() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  const tab = tabs[0];
  if (tabs.length !== 1 || tab.url !== demo || tab.pendingUrl || tab.id === undefined) {
    throw new Error("Local demo required");
  }
  return tab.id;
}

// Chrome copies this function into the isolated world without its module scope.
async function compareDemo(url: string, action: Action | null): Promise<Page | Outcome> {
  function inspect() {
    const source = document.querySelector('script#maple-offers[type="application/json"]');
    const text = source?.firstChild;
    const form = document.querySelector("form");
    const fields = document.querySelector("fieldset");
    const table = document.querySelector("tbody");
    const run = document.querySelector("#run");
    const cancel = document.querySelector("#cancel");
    if (
      window !== window.top ||
      location.href !== url ||
      document.visibilityState !== "visible" ||
      document.querySelector('meta[name="maple-gateway"]') ||
      !(source instanceof HTMLScriptElement) ||
      !(text instanceof Text) ||
      text.nextSibling ||
      text.length > 16384 ||
      !form ||
      form.noValidate ||
      form.hasAttribute("action") ||
      form.matches(":invalid") ||
      !fields ||
      fields.form !== form ||
      fields.id !== "fields" ||
      fields.disabled ||
      !table ||
      !fields.contains(table) ||
      table.rows.length !== 3 ||
      !(run instanceof HTMLButtonElement) ||
      run.type !== "submit" ||
      run.form !== form ||
      run.hidden ||
      run.disabled ||
      !(cancel instanceof HTMLButtonElement) ||
      !cancel.hidden ||
      form.querySelectorAll("input").length !== 14
    )
      return;
    const { runId, winner } = source.dataset;
    if (
      !runId ||
      !/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(runId) ||
      !winner ||
      !["0", "1", "2", "none"].includes(winner)
    )
      return;

    function numeric(input: HTMLInputElement, money: boolean) {
      return (
        input.type === "number" &&
        input.required &&
        input.min === (money ? "0.01" : "1") &&
        input.max === (money ? "1000000" : "365") &&
        input.step === (money ? "0.01" : "")
      );
    }
    const inputs = fields.querySelectorAll("input");
    if (
      inputs.length !== 14 ||
      Array.from(inputs).some(
        (input) =>
          input.form !== form ||
          !input.willValidate ||
          !input.validity.valid ||
          input.closest("[hidden],[inert]") ||
          !input.checkVisibility({ visibilityProperty: true }),
      )
    )
      return;
    const [budget, maxDays] = inputs;
    if (
      document.getElementById("budget") !== budget ||
      document.getElementById("maxDays") !== maxDays ||
      !numeric(budget, true) ||
      !numeric(maxDays, false)
    )
      return;
    const offers = [];
    for (const row of table.rows) {
      const controls = row.querySelectorAll("input");
      const [supplier, price, days, approval] = controls;
      if (
        controls.length !== 4 ||
        supplier.type !== "text" ||
        !supplier.required ||
        supplier.maxLength !== 64 ||
        supplier.value.length > 64 ||
        !numeric(price, true) ||
        !numeric(days, false) ||
        approval.type !== "checkbox"
      )
        return;
      offers.push({
        name: supplier.value.trim(),
        cents: Math.round(price.valueAsNumber * 100),
        days: days.valueAsNumber,
        approved: approval.checked,
      });
    }
    if (JSON.stringify(offers) !== text.data) return;
    const page = {
      runId,
      offers: text.data,
      budgetCents: Math.round(budget.valueAsNumber * 100),
      maxDays: maxDays.valueAsNumber,
    };
    return { page, winner, form, fields, budget, maxDays };
  }

  const current = inspect();
  if (!current) return "refused";
  if (!action) return current.page;

  const { permit, started, deadline } = action;
  const { before, budgetCents, maxDays, expiresAt } = permit;
  const { page, fields, form, budget } = current;
  const now = Date.now();
  if (
    page.runId !== before.runId ||
    page.offers !== before.offers ||
    page.budgetCents !== before.budgetCents ||
    page.maxDays !== before.maxDays ||
    !Number.isInteger(budgetCents) ||
    budgetCents < 1 ||
    budgetCents > 100000000 ||
    !Number.isInteger(maxDays) ||
    maxDays < 1 ||
    maxDays > 365 ||
    (budgetCents === page.budgetCents && maxDays === page.maxDays) ||
    !(
      started <= now &&
      now < expiresAt &&
      performance.timeOrigin + performance.now() < deadline
    )
  )
    return "refused";

  // The app disables fields synchronously, then restores them after publishing or resetting.
  budget.valueAsNumber = budgetCents / 100;
  current.maxDays.valueAsNumber = maxDays;
  form.requestSubmit();
  if (!fields.disabled) return "unknown";
  const completed = await new Promise<boolean>((resolve) => {
    const observer = new MutationObserver(() => finish(!fields.disabled));
    const timer = setTimeout(() => finish(false), 6000);
    function finish(ok: boolean) {
      clearTimeout(timer);
      observer.disconnect();
      resolve(ok);
    }
    observer.observe(fields, { attributes: true, attributeFilter: ["disabled"] });
  });
  const next = completed && inspect();
  return next &&
    next.page.runId !== before.runId &&
    next.page.offers === before.offers &&
    next.page.budgetCents === budgetCents &&
    next.page.maxDays === maxDays &&
    next.winner === String(permit.winner ?? "none")
    ? "verified"
    : "unknown";
}

/** Read the completed top-frame comparison for validation by preview(). */
export async function capture(live: () => boolean): Promise<Snapshot> {
  const tabId = await activeDemo();
  if (!live()) throw new Error("Preview cancelled");
  const results = await chrome.scripting.executeScript({
    target: { tabId, frameIds: [0] },
    world: "ISOLATED",
    func: compareDemo,
    args: [demo, null],
  });
  const frame = results[0];
  if (
    results.length !== 1 ||
    frame.frameId !== 0 ||
    !frame.documentId ||
    !frame.result ||
    typeof frame.result !== "object"
  )
    throw new Error("No completed local comparison");
  return { ...frame.result, tabId, documentId: frame.documentId };
}

/** Dispatch a consumed permit once. A missing acknowledgement cannot rule out a write. */
export async function apply(permit: Permit, live: () => boolean): Promise<Outcome> {
  const { tabId, documentId } = permit.before;
  const started = Date.now();
  const deadline = Math.min(
    permit.monotonicDeadline,
    performance.timeOrigin + performance.now() + 8000,
  );
  let dispatched = false;
  try {
    if (
      (await activeDemo()) !== tabId ||
      !live() ||
      Date.now() >= permit.expiresAt ||
      performance.timeOrigin + performance.now() >= deadline
    )
      return "refused";
    dispatched = true;
    const results = await chrome.scripting.executeScript({
      target: { tabId, documentIds: [documentId] },
      world: "ISOLATED",
      func: compareDemo,
      args: [demo, { permit, started, deadline }],
    });
    const frame = results[0];
    if (
      results.length === 1 &&
      frame.frameId === 0 &&
      frame.documentId === documentId &&
      (frame.result === "verified" || frame.result === "refused")
    )
      return frame.result;
  } catch {
    return dispatched ? "unknown" : "refused";
  }
  return "unknown";
}
