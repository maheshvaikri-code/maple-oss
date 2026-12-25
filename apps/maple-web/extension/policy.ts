import { parseRequest } from "../src/protocol.js";

export type Snapshot = Readonly<{
  tabId: number;
  documentId: string;
  runId: string;
  offers: string;
  budgetCents: number;
  maxDays: number;
}>;

export type Permit = Readonly<{
  id: string;
  before: Snapshot;
  budgetCents: number;
  maxDays: number;
  winner: number | null;
  expiresAt: number;
  monotonicDeadline: number;
}>;

const lifetimeMs = 30_000;
const outcomes = ["verified", "refused", "unknown", "expired", "cancelled"] as const;
type Outcome = (typeof outcomes)[number];

function validId(id: string) {
  return (
    typeof id === "string" &&
    /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(id)
  );
}

function readOffers(before: Snapshot) {
  const { tabId, documentId, runId, offers, budgetCents, maxDays } = before;
  if (
    Object.keys(before).length !== 6 ||
    !Number.isSafeInteger(tabId) ||
    tabId < 0 ||
    typeof documentId !== "string" ||
    !/^[!-~]{1,128}$/.test(documentId) ||
    !validId(runId) ||
    typeof offers !== "string" ||
    offers.length > 16 * 1024
  )
    throw new TypeError("Invalid demo snapshot");

  const request = parseRequest({ offers: JSON.parse(offers), budgetCents, maxDays });
  if (request.offers.length !== 3 || JSON.stringify(request.offers) !== offers)
    throw new TypeError("Expected three demo offers");
  return request.offers;
}

/** Bind the exact preview to a single confirmation in this popup. */
export function preview(snapshot: Snapshot, budgetText: string, daysText: string) {
  const before = Object.freeze({ ...snapshot });
  const offers = readOffers(before);
  if (
    typeof budgetText !== "string" ||
    !/^(0|[1-9]\d{0,6})(\.\d{1,2})?$/.test(budgetText) ||
    typeof daysText !== "string" ||
    !/^[1-9]\d{0,2}$/.test(daysText)
  )
    throw new TypeError("Enter a dollar amount and whole days");

  const [dollars, fraction = ""] = budgetText.split(".");
  const budgetCents = Number(dollars) * 100 + Number(fraction.padEnd(2, "0"));
  const maxDays = Number(daysText);
  parseRequest({ offers, budgetCents, maxDays });
  if (before.budgetCents === budgetCents && before.maxDays === maxDays)
    throw new RangeError("Change at least one limit");

  // Stable sort preserves the demo's input order on ties.
  const winner =
    offers
      .map((offer, index) => ({ ...offer, index }))
      .filter((o) => o.approved && o.cents <= budgetCents && o.days <= maxDays)
      .sort((a, b) => a.cents - b.cents || a.days - b.days)[0]?.index ?? null;

  const start = Date.now();
  const monotonic = performance.now();
  const permit = Object.freeze({
    id: crypto.randomUUID(),
    before,
    budgetCents,
    maxDays,
    winner,
    expiresAt: start + lifetimeMs,
    monotonicDeadline: performance.timeOrigin + monotonic + lifetimeMs,
  });
  let pending = true;
  return Object.freeze({
    ...permit,
    cancel() {
      pending = false;
    },
    take(): Permit {
      if (!pending) throw new Error("Preview unavailable");
      pending = false;
      const elapsed = performance.now() - monotonic;
      const wall = Date.now();
      if (!(elapsed >= 0 && elapsed < lifetimeMs && wall >= start && wall < permit.expiresAt))
        throw new Error("Preview expired");
      return permit;
    },
  });
}

/** Unsigned local checksum of the action ID, outcome and UTC timestamp only. */
export async function receipt(id: string, outcome: Outcome) {
  if (!validId(id) || !outcomes.includes(outcome)) throw new TypeError("Invalid receipt");
  const fields = { id, outcome, at: new Date().toISOString() };
  const encoded = new TextEncoder().encode(JSON.stringify(fields));
  const hash = await crypto.subtle.digest("SHA-256", encoded);
  const digest = Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, "0")).join(
    "",
  );
  return Object.freeze({ ...fields, digest });
}
