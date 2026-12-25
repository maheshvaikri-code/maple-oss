import assert from "node:assert/strict";
import { test } from "node:test";
import { registerAgent, serveAgent, summarize } from "../dist/agents.js";

const origin = "https://example.test";
const identity = (x) => x;
function setup(t, failAt) {
  const pool = [];
  globalThis.location = new URL(origin);
  globalThis.Worker = class {
    stopped = 0;
    constructor(url, options) {
      assert.equal(options.type, "module");
      if (pool.length === failAt) throw new Error("startup");
      this.url = String(url);
      pool.push(this);
    }
    postMessage(data) {
      this.input = structuredClone(data);
    }
    reply(data) {
      this.onmessage?.({ data });
    }
    terminate() {
      this.stopped++;
    }
  };
  t.after(() => {
    delete globalThis.Worker;
    delete globalThis.location;
    for (const worker of pool) {
      assert.equal(worker.stopped, 1);
      assert.equal(worker.onmessage, null);
    }
  });
  return pool;
}
const echo = () => registerAgent(new URL("/echo.js", origin), identity, identity);
const invalid = [
  new Date(),
  undefined,
  NaN,
  Infinity,
  1n,
  () => {},
  Array(2),
  "é".repeat(8192),
  Array(2048).fill(null),
  Object.create({}),
  Object.defineProperty({}, "field", {
    get() {
      throw Error("getter");
    },
    enumerable: true,
  }),
];
const cycle = {};
cycle.a = cycle;
invalid.push(cycle);
test("deny untrusted scripts and invalid batches before launch", async (t) => {
  const pool = setup(t);
  for (const url of [
    "https://elsewhere.test/a.js",
    "data:,",
    "blob:https://example.test/id",
    "https://me@example.test/",
  ])
    assert.throws(() => registerAgent(new URL(url), identity, identity), TypeError);
  const run = echo();
  for (const value of invalid) await assert.rejects(run([1, value]), TypeError);
  for (const batch of [[], Array(9).fill(null), Array(1)]) await assert.rejects(run(batch));
  for (const timeoutMs of [0, 1.2, 30001])
    await assert.rejects(run([1], { timeoutMs }), RangeError);
  await assert.rejects(run([1], { signal: AbortSignal.abort() }), { name: "AbortError" });
  for (const values of [[], [1.2], [-1000001], [1000001], ["1"], Array(257).fill(0), Array(1)])
    await assert.rejects(summarize(values), TypeError);
  assert.equal(pool.length, 0);
});
test("partial startup failure stops siblings", async (t) => {
  setup(t, 1);
  await assert.rejects(echo()([1, 2]), /startup/);
});
test("timeouts stop stalled workers", async (t) => {
  setup(t);
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const run = echo()([1], { timeoutMs: 10 });
  t.mock.timers.tick(10);
  await assert.rejects(run, { name: "TimeoutError" });
});
test("worker faults and invalid outputs stop all siblings", async (t) => {
  const pool = setup(t);
  for (const event of ["onerror", "onmessageerror"]) {
    const run = echo()([1, 2]);
    pool.at(-1)[event]({});
    await assert.rejects(run, /failed/);
  }
  for (const value of [...invalid, null]) {
    const run = echo()([1, 2]);
    pool.at(-1).reply(value === null ? null : { ok: true, value });
    await assert.rejects(run, TypeError);
  }
});
test("capacity shared across registrations, abort releases all slots", async (t) => {
  const pool = setup(t);
  const control = new AbortController();
  const run = echo()(Array(8).fill(1), { signal: control.signal });
  await assert.rejects(echo()([1]), /busy/);
  assert.equal(pool.length, 8);
  control.abort();
  await assert.rejects(run, { name: "AbortError" });
  const next = echo()([1]);
  pool.at(-1).reply({ ok: true, value: 1 });
  assert.deepEqual(await next, [1]);
});
function scope(t) {
  const replies = [];
  globalThis.self = { postMessage: (data) => replies.push(data) };
  t.after(() => {
    delete globalThis.self;
  });
  return async (worker) => {
    await self.onmessage({ data: worker.input });
    worker.reply(replies.shift());
  };
}
test("independent async worker snapshots input and returns ordered results", async (t) => {
  const pool = setup(t);
  const execute = scope(t);
  serveAgent(identity, async ({ x }) => x * 2);
  const url = new URL("/double.js", origin);
  const run = registerAgent(url, identity, identity);
  url.host = "elsewhere.test";
  const input = [{ x: 2 }, { x: 3 }];
  const job = run(input);
  input[0].x = 100;
  assert.equal(pool.length, 2);
  assert.equal(pool[0].url, origin + "/double.js");
  await execute(pool[1]);
  await execute(pool[0]);
  assert.deepEqual(await job, [4, 6]);
});
test("worker rejects oversized output and hides handler errors", async (t) => {
  const pool = setup(t);
  const execute = scope(t);
  for (const handler of [
    () => "a".repeat(16385),
    () => {
      throw Error("secret");
    },
  ]) {
    serveAgent(identity, handler);
    const run = echo()([1]);
    await execute(pool.at(-1));
    await assert.rejects(run, /failed/);
  }
});
test("summary launches two workers and matches reference at boundaries", async (t) => {
  const pool = setup(t);
  const execute = scope(t);
  await import("../dist/agent-worker.js");
  for (const values of [[0], [1, -2, 3], Array(256).fill(1000000), [-1000000, 1000000]]) {
    const before = pool.length;
    const run = summarize(values);
    assert.equal(pool.length, before + 2);
    await execute(pool.at(-1));
    await execute(pool.at(-2));
    assert.deepEqual(await run, {
      sum: values.reduce((a, b) => a + b, 0),
      min: Math.min(...values),
      max: Math.max(...values),
    });
  }
});
test("custom parsers reject bad inputs before launch and invalid replies on receipt", async (t) => {
  const pool = setup(t);
  const number = (x) => {
    if (typeof x !== "number") throw new TypeError("Expected number");
    return x;
  };
  const run = registerAgent(new URL("/double.js", origin), number, number);
  await assert.rejects(run([2, "3"]), /Expected number/);
  assert.equal(pool.length, 0);
  const job = run([2]);
  pool[0].reply({ ok: true, value: "4" });
  await assert.rejects(job, /Expected number/);
});
test("summary rejects malformed extrema and misdirected results", async (t) => {
  const pool = setup(t);
  for (const [sum, bounds] of [
    [1, { min: 5, max: 3 }],
    [1, { min: -1000001, max: 0 }],
    [1.5, { min: 1, max: 1 }],
    [{ min: 1, max: 1 }, 1],
  ]) {
    const run = summarize([1]);
    pool.at(-2).reply({ ok: true, value: sum });
    pool.at(-1).reply({ ok: true, value: bounds });
    await assert.rejects(run, TypeError);
  }
});
