import { bindControls } from "./controls.js";
import { parseRequest } from "../src/protocol.js";

declare const chrome: {
  tabs: {
    query(filter: {
      active: true;
      currentWindow: true;
    }): Promise<{ id?: number; url?: string }[]>;
  };
  scripting: {
    executeScript(details: {
      target: { tabId: number; frameIds: [0] };
      func: typeof readOffers;
      args: [string];
    }): Promise<{ result?: unknown }[]>;
  };
};

const demo = "http://127.0.0.1:4173/";
const button = document.querySelector<HTMLButtonElement>("#read")!;
const status = document.querySelector<HTMLElement>('[role="status"]')!;
const list = document.querySelector("ol")!;
const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });

// Chromium serializes this function into the isolated world. Recheck after navigation.
function readOffers(expected: string): string | null {
  if (window !== window.top || location.href !== expected) return null;
  if (document.querySelector('meta[name="maple-gateway"]')) return null;
  const source = document.querySelector('script#maple-offers[type="application/json"]');
  const text = source?.firstChild;
  if (!(text instanceof Text) || text.nextSibling || text.length > 16384) return null;
  return text.data || null;
}

async function review(signal: AbortSignal) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  signal.throwIfAborted();
  if (tab?.url !== demo || tab.id === undefined) {
    status.textContent = "Open the local MAPLE demo and try again.";
    return;
  }
  const [data] = await chrome.scripting.executeScript({
    target: { tabId: tab.id, frameIds: [0] },
    func: readOffers,
    args: [demo],
  });
  signal.throwIfAborted();
  if (typeof data?.result !== "string") {
    status.textContent = "No snapshot available. Run a comparison and try again.";
    return;
  }
  // Use protocol ceilings solely for validation. The page shares no user limits.
  const { offers } = parseRequest({
    offers: JSON.parse(data.result),
    budgetCents: 100000000,
    maxDays: 365,
  });
  // The producer emits JSON.stringify(offers). Reject duplicate keys and lossy parses.
  if (JSON.stringify(offers) !== data.result) throw new TypeError("Unexpected offer encoding");
  offers.sort((a, b) => a.cents - b.cents || a.days - b.days);
  for (const { name, cents, days, approved } of offers) {
    const row = document.createElement("li");
    const label = document.createElement("b");
    label.textContent = name;
    const delivery = days === 1 ? "1 day" : days + " days";
    const policy = approved ? "Approved" : "Unapproved";
    row.append(label, [usd.format(cents / 100), delivery, policy].join(" · "));
    list.append(row);
  }
  status.textContent =
    "Sorted by price. Approval labels come from the demo. Check your budget and deadline there.";
}

const controls = bindControls(button, status, list);

button.addEventListener("click", async (event) => {
  if (!event.isTrusted || button.disabled) return;
  if (button.ariaDisabled === "true") return;
  controls.startRead();
  button.ariaDisabled = "true";
  list.replaceChildren();
  status.textContent = "Reading offers…";
  const controller = new AbortController();
  const timer = setTimeout(() => {
    controller.abort();
    status.textContent = "The demo took too long to respond. Reload it and try again.";
    controls.endRead();
    button.ariaDisabled = "false";
  }, 5000);
  try {
    await review(controller.signal);
  } catch {
    if (!controller.signal.aborted) {
      status.textContent =
        "Couldn’t verify offers. Reopen the local demo and run a comparison.";
    }
  } finally {
    clearTimeout(timer);
    if (!controller.signal.aborted) {
      controls.endRead();
      button.ariaDisabled = "false";
    }
  }
});
