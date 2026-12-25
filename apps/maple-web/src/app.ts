import { observe, failure } from "./observe.js";
import { assessComparison } from "./evaluate.js";
import { mountAssistant } from "./widget.js";
import { compare } from "./runtime.js";
import { save, restore, clear, observations } from "./local.js";
import { roles, type Request, type Run } from "./types.js";

const demo: Request = {
  budgetCents: 500000,
  maxDays: 7,
  offers: [
    { name: "Northstar Supply", cents: 425000, days: 5, approved: true },
    { name: "Apex Industrial", cents: 395000, days: 9, approved: true },
    { name: "Harbor Goods", cents: 510000, days: 3, approved: false },
  ],
};
const usd = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 0,
});
const reasons = { cost: "Over budget", delivery: "Too slow", policy: "Unapproved" };
const form = document.querySelector("form")!;
const fields = document.querySelector("fieldset")!;
const table = document.querySelector("tbody")!;
const template = document.querySelector("template")!;
const element = (id: string) => document.getElementById(id)!;
const button = (id: string) => document.querySelector<HTMLButtonElement>("#" + id)!;
const input = (id: string) => document.querySelector<HTMLInputElement>("#" + id)!;
const connected = !!document.querySelector('meta[name="maple-gateway"]');
const notice = element("notice");
let current: Run | undefined;
let active: AbortController | undefined;

function setInputs(data: Request) {
  input("budget").valueAsNumber = data.budgetCents / 100;
  input("maxDays").valueAsNumber = data.maxDays;
  table.replaceChildren();
  data.offers.forEach((offer, index) => {
    const row = template.content.cloneNode(true) as DocumentFragment;
    const controls = row.querySelectorAll("input");
    ["name", "price", "days", "approved"].forEach((key, position) => {
      controls[position].id = key + index;
      controls[position].setAttribute("aria-label", `Supplier ${index + 1} ${key}`);
    });
    const [name, price, days, approved] = controls;
    name.value = offer.name;
    price.valueAsNumber = offer.cents / 100;
    days.valueAsNumber = offer.days;
    approved.checked = offer.approved;
    const initial = row.querySelector("b")!;
    const refresh = () => {
      initial.textContent = name.value.trim().charAt(0).toUpperCase();
    };
    refresh();
    name.addEventListener("input", refresh);
    row.querySelector(".outcome")!.id = "outcome" + index;
    table.append(row);
  });
}

function readInputs(): Request | undefined {
  const names = new Set<string>();
  const offers = Array.from(table.rows, (row) => {
    const [supplier, price, days, approved] = row.querySelectorAll("input");
    const name = supplier.value.trim();
    if (!/^[ -~]{1,64}$/.test(name))
      supplier.setCustomValidity("Use a name with printable ASCII characters.");
    else if (names.has(name.toLowerCase()))
      supplier.setCustomValidity("Enter a unique supplier name.");
    names.add(name.toLowerCase());
    return {
      name,
      cents: Math.round(price.valueAsNumber * 100),
      days: days.valueAsNumber,
      approved: approved.checked,
    };
  });
  if (!form.reportValidity()) return;
  return {
    offers,
    budgetCents: Math.round(input("budget").valueAsNumber * 100),
    maxDays: input("maxDays").valueAsNumber,
  };
}

function reset(title: string, detail: string) {
  const snapshot = element("maple-offers");
  snapshot.textContent = "";
  delete snapshot.dataset.runId;
  delete snapshot.dataset.winner;
  window.dispatchEvent(new CustomEvent("maple:comparison", { detail: null }));
  current = undefined;
  button("export").disabled = true;
  element("winner").textContent = title;
  element("quote").textContent = "";
  element("reason").textContent = detail;
  table.querySelectorAll(".outcome").forEach((item) => {
    item.textContent = "—";
    item.className = "outcome";
  });
  for (const role of roles) {
    element(role).querySelector("small")!.textContent = active ? "Running…" : "Pending";
    element(role).querySelector("span")!.textContent = "";
  }
}

function ready() {
  reset("Ready to compare", "Run a comparison to check these offers.");
}

function showResults(data: Request, run: Run) {
  const selected = run.winner === null ? undefined : data.offers[run.winner];
  element("winner").textContent = selected?.name ?? "No match";
  if (selected) {
    const days = selected.days === 1 ? "1 day" : selected.days + " days";
    element("quote").textContent = usd.format(selected.cents / 100) + "  ·  " + days;
    const savings = (data.budgetCents - selected.cents) / 100;
    element("reason").textContent =
      "Lowest eligible price. " +
      (savings ? usd.format(savings) + " under budget." : "Exactly on budget.");
  } else {
    element("reason").textContent =
      "No offer passed all three checks. Review the results and adjust your inputs.";
  }
  for (const check of run.checks) {
    const cell = element(check.role);
    cell.querySelector("small")!.textContent =
      `${check.passed.filter(Boolean).length} of ${data.offers.length} passed`;
    cell.querySelector("span")!.textContent = check.durationMs.toFixed(1) + " ms";
  }
  data.offers.forEach((_, i) => {
    const failed = run.checks
      .filter((check) => !check.passed[i])
      .map((check) => reasons[check.role]);
    const outcome = element("outcome" + i);
    outcome.textContent = failed.join(" · ") || (run.winner === i ? "Best offer" : "Eligible");
    outcome.classList.add(failed.length ? "failed" : "passed");
  });
  current = run;
  button("export").disabled = false;
}

async function start() {
  if (active || fields.disabled) return;
  const data = readInputs();
  if (!data) return;
  notice.textContent = "";
  const controller = new AbortController();
  active = controller;
  const interacting = form.contains(document.activeElement);
  fields.disabled = true;
  button("run").hidden = true;
  button("cancel").hidden = false;
  if (interacting) button("cancel").focus({ preventScroll: true });
  button("clear").disabled = button("restore").disabled = button("save").disabled = true;
  reset("Comparing offers…", "Three agents are checking these inputs.");
  const finish = observe("comparison");
  try {
    const result = await compare(data, {
      signal: controller.signal,
      onCheck: (role) => {
        element(role).querySelector("small")!.textContent = "Checked";
      },
    });
    finish(
      result.winner === null ? "miss" : "ok",
      () => assessComparison(data, result),
      result.id,
    );
    showResults(data, result);
    if (!connected) {
      const snapshot = element("maple-offers");
      snapshot.dataset.runId = result.id;
      snapshot.dataset.winner = String(result.winner ?? "none");
      snapshot.textContent = JSON.stringify(data.offers);
    }
    window.dispatchEvent(
      new CustomEvent("maple:comparison", {
        detail: { id: result.id, request: data },
      }),
    );
  } catch (error) {
    finish(failure(error, controller.signal));
    active = undefined;
    reset(
      controller.signal.aborted ? "Comparison canceled" : "Comparison failed",
      "Run again to retry all three checks.",
    );
  } finally {
    active = undefined;
    fields.disabled = false;
    button("run").hidden = false;
    const refocus = document.activeElement === button("cancel");
    button("cancel").hidden = true;
    button("clear").disabled = button("restore").disabled = button("save").disabled = false;
    if (refocus) button("run").focus();
  }
}

async function checkpoint(action: string) {
  if (fields.disabled) return;
  if (
    action === "clear" &&
    !confirm("Clear the saved inputs from this browser? Current inputs will stay on screen.")
  )
    return;
  const data = action === "save" ? readInputs() : undefined;
  if (action === "save" && !data) return;
  fields.disabled = button("run").disabled = true;
  notice.textContent = "Accessing local storage…";
  try {
    if (data) {
      await save(data);
      notice.textContent = "Inputs saved in this browser.";
    } else if (action === "restore") {
      const saved = await restore();
      if (!saved) {
        notice.textContent = "No saved inputs in this browser.";
        return;
      }
      setInputs(saved);
      ready();
      notice.textContent = "Inputs restored. Run comparison to refresh results.";
    } else {
      await clear();
      notice.textContent = "Saved inputs cleared.";
    }
  } catch {
    notice.textContent = "Could not " + action + " inputs. Check browser storage and retry.";
  } finally {
    fields.disabled = button("run").disabled = false;
  }
}

form.addEventListener("input", () => {
  table.querySelectorAll("input").forEach((item) => item.setCustomValidity(""));
  notice.textContent = "";
  ready();
});
form.addEventListener("submit", (event) => {
  event.preventDefault();
  void start();
});
button("cancel").onclick = () => active?.abort();
window.addEventListener("pagehide", () => active?.abort());
for (const action of ["save", "restore", "clear"]) {
  button(action).onclick = () => void checkpoint(action);
}
button("export").onclick = () => {
  if (!current) return;
  const link = document.createElement("a");
  link.download = "maple-metrics.json";
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(observations(current))], { type: "application/json" }),
  );
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
if (connected) {
  document.querySelector(".local")!.textContent = "Gateway enabled";
}
mountAssistant();
setInputs(demo);
void start();
