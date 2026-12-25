import { test } from "node:test";
import assert from "node:assert/strict";
import { compare } from "../dist/runtime.js";
import { evaluate } from "../dist/checks.js";

const input = {
  budgetCents: 100,
  maxDays: 3,
  offers: [
    { name: "A", cents: 100, days: 3, approved: true },
    { name: "B", cents: 100, days: 2, approved: true },
    { name: "C", cents: 100, days: 2, approved: true },
    { name: "D", cents: 1, days: 4, approved: true },
    { name: "E", cents: 1, days: 1, approved: false },
    { name: "F", cents: 101, days: 1, approved: true },
  ],
};

function workers(t, failAt) {
  const previous = globalThis.Worker;
  const pool = [];
  globalThis.Worker = class {
    terminated = 0;
    constructor(url, { type }) {
      assert.equal(url.href, new URL("../dist/worker.js", import.meta.url).href);
      assert.equal(type, "module");
      if (pool.length === failAt) throw new Error("construction failed");
      pool.push(this);
    }
    postMessage(data) {
      assert.equal(this.assignment, undefined);
      this.assignment = structuredClone(data);
    }
    reply(data = evaluate(this.assignment)) {
      this.onmessage?.({ data });
    }
    terminate() {
      this.terminated++;
    }
  };
  t.after(() => {
    if (previous === undefined) delete globalThis.Worker;
    else globalThis.Worker = previous;
    for (const worker of pool) assert.equal(worker.terminated, 1);
  });
  return pool;
}

test("bad input, out-of-range deadlines and pre-cancel launch nothing", async (t) => {
  const pool = workers(t);
  await assert.rejects(compare({ ...input, offers: [] }), TypeError);
  for (const timeoutMs of [0, 30001, 1.5, NaN, Infinity, null, "1"]) {
    await assert.rejects(compare(input, { timeoutMs }), RangeError);
  }
  await assert.rejects(compare(input, { signal: AbortSignal.abort() }), { name: "AbortError" });
  assert.equal(pool.length, 0);
});

test("partial startup failure stops previously started workers", async (t) => {
  const pool = workers(t, 1);
  await assert.rejects(compare(input), /construction failed/);
  assert.equal(pool.length, 1);
});

for (const event of ["onerror", "onmessageerror"]) {
  test(event + " rejects and stops all workers", async (t) => {
    const pool = workers(t);
    const run = compare(input);
    pool[1][event]({});
    await assert.rejects(run, /delivery/);
  });
}

test("rejects a valid response bound to a different request", async (t) => {
  const pool = workers(t);
  const first = compare(input);
  const second = compare(input);
  pool[0].reply(evaluate(pool[3].assignment));
  await assert.rejects(first, TypeError);
  pool.slice(3).forEach((worker) => worker.reply());
  assert.equal((await second).winner, 1);
});

test("deadlines reject stalled comparisons", async (t) => {
  const pool = workers(t);
  for (const timeoutMs of [1, undefined]) {
    t.mock.timers.enable({ apis: ["setTimeout"] });
    const run = compare(input, { timeoutMs });
    t.mock.timers.tick(timeoutMs ?? 5000);
    await assert.rejects(run, { name: "TimeoutError" });
    t.mock.timers.reset();
  }
  assert.equal(pool.length, 6);
});

test("overload fails immediately, cancellation releases capacity", async (t) => {
  const pool = workers(t);
  const control = new AbortController();
  const runs = Array.from({ length: 4 }, () => compare(input, { signal: control.signal }));
  await assert.rejects(compare(input), /busy/i);
  assert.equal(pool.length, 12);
  control.abort();
  await Promise.all(runs.map((run) => assert.rejects(run, { name: "AbortError" })));
  const next = compare(input, { timeoutMs: 30000 });
  pool.slice(12).forEach((worker) => worker.reply());
  assert.equal((await next).winner, 1);
});

test("progress callback can cancel the final check", async (t) => {
  const pool = workers(t);
  const controller = new AbortController();
  const run = compare(input, {
    signal: controller.signal,
    onCheck(role) {
      if (role === "policy") controller.abort();
    },
  });
  pool.forEach((worker) => worker.reply());
  await assert.rejects(run, { name: "AbortError" });
});

test("parallel results retain role order, inclusive bounds and stable tie breaks", async (t) => {
  const pool = workers(t);
  const request = structuredClone(input);
  const progress = [];
  const run = compare(request, {
    onCheck(role, passed) {
      progress.push(role);
      passed.fill(false);
    },
  });
  request.offers[0].cents = 1;
  assert.equal(pool.length, 3);
  for (const worker of pool.toReversed()) {
    worker.reply();
    worker.reply();
  }
  const result = await run;
  assert.deepEqual(progress, ["policy", "delivery", "cost"]);
  assert.deepEqual(
    result.checks.map((check) => check.role),
    ["cost", "delivery", "policy"],
  );
  assert.deepEqual(
    result.checks.map((check) => check.passed),
    [
      [true, true, true, true, true, false],
      [true, true, true, false, true, true],
      [true, true, true, true, false, true],
    ],
  );
  assert.equal(result.winner, 1);
  for (const check of result.checks) {
    assert.equal(check.result.payload.packet.contextId, result.id);
    assert.ok(check.durationMs >= 0 && check.durationMs <= result.durationMs);
  }
});

test("cheapest eligible offer wins, no eligible offers gives null", async (t) => {
  const pool = workers(t);
  for (const winner of [0, null]) {
    const run = compare({
      ...input,
      budgetCents: winner === null ? 1 : 100,
      offers: [{ ...input.offers[0], cents: 99 }, ...input.offers.slice(1)],
    });
    pool.slice(-3).forEach((worker) => worker.reply());
    assert.equal((await run).winner, winner);
  }
});

test("worker rejects malformed, unknown and misdirected assignments", (t) => {
  const pool = workers(t);
  const run = compare(input);
  const { task } = pool[0].assignment;
  for (const value of [
    null,
    { task },
    { role: "other", task },
    { role: "policy", task },
    { role: "cost", task, extra: true },
  ]) {
    assert.throws(() => evaluate(value), TypeError);
  }
  pool.forEach((worker) => worker.reply());
  return run;
});

test("a post failure and a throwing progress handler both clean up", async (t) => {
  const pool = workers(t);
  const mock = t.mock.method(Worker.prototype, "postMessage", () => {
    throw new Error("post failed");
  });
  await assert.rejects(compare(input), /post failed/);
  mock.mock.restore();
  const run = compare(input, {
    onCheck() {
      throw new Error("progress failed");
    },
  });
  pool.at(-1).reply();
  await assert.rejects(run, /progress failed/);
  assert.equal(pool.length, 4);
});
