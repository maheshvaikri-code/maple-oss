import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { test } from "node:test";
import { preview, receipt } from "../dist/extension/extension/policy.js";

const rows = [
  { name: "A", cents: 101, days: 1, approved: true },
  { name: "B", cents: 100, days: 2, approved: true },
  { name: "C", cents: 1, days: 1, approved: false },
];
const snapshot = {
  tabId: 42,
  documentId: "demo",
  runId: "acff47f7-d198-4fe6-a83f-1fe12b7bc82e",
  offers: JSON.stringify(rows),
  budgetCents: 200,
  maxDays: 4,
};

test("refuse malformed, noncanonical or out-of-scope snapshots", () => {
  for (const change of [
    { tabId: -1 },
    { tabId: 1.5 },
    { documentId: " " },
    { documentId: "d".repeat(1024) },
    { runId: snapshot.runId.toUpperCase() },
    { runId: snapshot.runId.replace("-4", "-5") },
    { offers: "[" },
    { offers: " ".repeat(16384) + snapshot.offers },
    { offers: " " + snapshot.offers },
    { offers: JSON.stringify(rows.slice(1)) },
    { offers: JSON.stringify([...rows, { ...rows[0], name: "D" }]) },
    { offers: JSON.stringify([rows[0], rows[1], { ...rows[2], name: "a" }]) },
    { budgetCents: 0 },
    { maxDays: 366 },
    { extra: true },
  ])
    assert.throws(() => preview({ ...snapshot, ...change }, "1", "2"));
});

test("refuse unchanged limits and ambiguous or out-of-range amounts and days", () => {
  assert.throws(() => preview(snapshot, "2.00", "4"));
  for (const amount of [
    "",
    0,
    1,
    "0",
    "0.00",
    "01",
    "+1",
    "-1",
    ".5",
    "1.",
    "1.234",
    "1e2",
    " 1",
    "1\n",
    "1000000.01",
  ])
    assert.throws(() => preview(snapshot, amount, "2"));
  for (const days of ["", 1, "0", "-2", "2.0", "02", "2e1", " 2", "366"])
    assert.throws(() => preview(snapshot, "1", days));
});

test("predict by approval, inclusive limits, cost, speed and input order", () => {
  assert.equal(preview(snapshot, "1", "2").winner, 1);
  assert.equal(preview(snapshot, "1.01", "1").winner, 0);
  assert.equal(preview(snapshot, "0.01", "365").winner, null);
  assert.equal(preview(snapshot, "1000000.00", "365").budgetCents, 100000000);
  assert.equal(preview(snapshot, "1.1", "1").budgetCents, 110);
  const tied = rows.map((r) => ({ ...r, cents: 100, approved: true }));
  const rank = () => preview({ ...snapshot, offers: JSON.stringify(tied) }, "1", "3").winner;
  assert.equal(rank(), 0);
  tied[0].days = 3;
  assert.equal(rank(), 2);
});

test("freeze a detached preview and consume or cancel exactly once", () => {
  const input = { ...snapshot };
  const p = preview(input, "1", "2");
  input.tabId++;
  assert.deepEqual(p.before, snapshot);
  assert.throws(() => p.before.tabId++);
  assert.throws(() => p.maxDays++);
  const permit = p.take();
  assert.equal(permit.id, p.id);
  assert.equal(permit.before, p.before);
  assert.throws(() => permit.budgetCents++);
  assert.throws(() => p.take());
  const other = preview(snapshot, "1", "2");
  assert.notEqual(other.id, p.id);
  other.cancel();
  assert.throws(() => other.take());
});

test("either clock expiring or reversing invalidates approval permanently", (t) => {
  let wall = 100000,
    mono = 20;
  t.mock.method(Date, "now", () => wall);
  t.mock.method(performance, "now", () => mono);
  for (const [w, m] of [
    [30000, 0],
    [0, 30000],
    [-1, 0],
    [0, -1],
  ]) {
    const p = preview(snapshot, "1", "2");
    assert.equal(p.expiresAt, 130000);
    wall += w;
    mono += m;
    assert.throws(() => p.take());
    wall -= w;
    mono -= m;
    assert.throws(() => p.take());
  }
  const p = preview(snapshot, "1", "2");
  wall += 29999;
  mono += 29999;
  assert.equal(p.take().id, p.id);
});

test("receipt hashes only redacted fields for each terminal outcome", async () => {
  const { id } = preview(snapshot, "1", "2");
  for (const outcome of ["verified", "refused", "unknown", "expired", "cancelled"]) {
    const record = await receipt(id, outcome);
    const fields = { id, outcome, at: record.at };
    assert.equal(new Date(record.at).toISOString(), record.at);
    assert.deepEqual(record, {
      ...fields,
      digest: createHash("sha256").update(JSON.stringify(fields)).digest("hex"),
    });
  }
  await assert.rejects(receipt(snapshot.offers, "unknown"));
  await assert.rejects(receipt(id, snapshot.offers));
});

test("dispatch keeps the original monotonic deadline across wall skew and tab lookup", async (t) => {
  const { apply } = await import("../dist/extension/extension/demo.js");
  let mono = 0,
    wall = 100000,
    delay = 0,
    live = true;
  t.mock.method(performance, "now", () => mono);
  t.mock.method(Date, "now", () => wall);
  const deadlines = [];
  const previous = globalThis.chrome;
  t.after(() => {
    if (previous === undefined) delete globalThis.chrome;
    else globalThis.chrome = previous;
  });
  globalThis.chrome = {
    tabs: {
      async query() {
        mono += delay;
        return [{ id: snapshot.tabId, url: "http://127.0.0.1:4173/" }];
      },
    },
    scripting: {
      async executeScript({ args }) {
        deadlines.push(args[1].deadline - performance.timeOrigin);
        return [];
      },
    },
  };
  for (const [ms, active] of [
    [0, true],
    [500, true],
    [0, false],
  ]) {
    mono = 0;
    wall = 100000;
    const plan = preview(snapshot, "1", "2");
    mono = 29900;
    wall += 24900;
    delay = ms;
    live = active;
    const result = await apply(plan.take(), () => live);
    assert.equal(result, ms || !active ? "refused" : "unknown");
    assert.deepEqual(deadlines, [30000]);
  }
});
