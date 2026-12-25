import test from "node:test";
import assert from "node:assert/strict";
import { clear, observations, restore, save } from "../dist/local.js";
import { taskFor, resultFor } from "../dist/protocol.js";
import { roles } from "../dist/types.js";

const request = {
  offers: [{ name: "Private Supplier", cents: 123456, days: 2, approved: true }],
  budgetCents: 123457,
  maxDays: 3,
};
function run(input = request) {
  const id = crypto.randomUUID();
  const checks = roles.map((role) => {
    const task = taskFor(role, input, id);
    const passed = [role !== "policy" || input.offers[0].approved];
    return { role, task, result: resultFor(task, passed), passed, durationMs: 1.8 };
  });
  return {
    id,
    startedMs: 1000,
    durationMs: 3.2,
    checks,
    winner: input.offers[0].approved ? 0 : null,
  };
}

test("reject incomplete, foreign or malformed run metadata", () => {
  for (const change of [
    { id: "Private" },
    { id: crypto.randomUUID() },
    { checks: [] },
    { startedMs: 253402300800000 },
    { startedMs: -1 },
    { startedMs: 1.5 },
    { durationMs: NaN },
    { durationMs: -0.1 },
    { winner: 1 },
    { winner: null },
  ])
    assert.throws(() => observations({ ...run(), ...change }), TypeError);
  for (const change of [
    { role: "Private" },
    { role: "policy" },
    { durationMs: Infinity },
    { result: run().checks[0].result },
    { passed: [false] },
  ]) {
    const data = run();
    Object.assign(data.checks[0], change);
    assert.throws(() => observations(data), TypeError);
  }
});

test("observe exports stable content-free workflow and child events", () => {
  const data = run();
  const events = observations(data);
  assert.deepEqual(observations(data), events);
  const base = {
    version: 1,
    tenant: "local",
    producer: "maple-web",
    trace_id: data.id,
    timestamp_ms: 1000,
    workflow: "compare-offers",
    status: "ok",
  };
  const parent = data.id + ":workflow";
  assert.deepEqual(events, [
    { ...base, event_id: parent, kind: "workflow", agent: "coordinator", duration_ms: 3 },
    ...roles.map((agent) => ({
      ...base,
      event_id: data.id + ":" + agent,
      parent_id: parent,
      kind: "agent",
      agent,
      duration_ms: 2,
    })),
  ]);
  const denied = run({ ...request, offers: [{ ...request.offers[0], approved: false }] });
  assert.equal(observations(denied)[0].status, "miss");
});

function mockStorage(t, open) {
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, "indexedDB");
  Object.defineProperty(globalThis, "indexedDB", { configurable: true, value: { open } });
  t.after(() => {
    if (descriptor) Object.defineProperty(globalThis, "indexedDB", descriptor);
    else delete globalThis.indexedDB;
  });
}

test("invalid save never opens storage, unavailable storage rejects", async (t) => {
  let opens = 0;
  const denied = new Error("storage denied");
  mockStorage(t, () => {
    opens++;
    throw denied;
  });
  await assert.rejects(save({ ...request, budgetCents: 0 }), TypeError);
  assert.equal(opens, 0);
  for (const operation of [restore, clear, () => save(request)]) {
    await assert.rejects(operation(), denied);
  }
});

test("stalled open times out and closes a late connection", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let closed = false;
  const open = {
    result: {
      close() {
        closed = true;
      },
    },
  };
  mockStorage(t, () => open);
  const pending = restore();
  t.mock.timers.tick(10000);
  await assert.rejects(pending, /timed out/);
  open.onsuccess();
  assert.ok(closed);
});

test("untrusted checkpoints and failed commits reject and close", async (t) => {
  let stored;
  let closed = 0;
  const failure = new Error("quota");
  mockStorage(t, () => {
    const db = {
      close() {
        closed++;
      },
      transaction() {
        const tx = {
          objectStore: () => ({
            get() {
              queueMicrotask(() => tx.oncomplete());
              return { result: stored };
            },
            put() {
              queueMicrotask(() => tx.onabort());
              return {};
            },
          }),
          error: failure,
        };
        return tx;
      },
    };
    const open = { result: db };
    queueMicrotask(() => open.onsuccess());
    return open;
  });
  for (stored of [
    { version: 0, request },
    { version: 2, request },
    { version: 1, request, extra: true },
    { version: 1, request: { ...request, maxDays: -1 } },
  ]) {
    await assert.rejects(restore(), TypeError);
  }
  await assert.rejects(save(request), failure);
  assert.equal(closed, 5);
});
