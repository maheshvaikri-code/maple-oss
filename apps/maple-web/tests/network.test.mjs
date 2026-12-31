import assert from "node:assert/strict";
import test from "node:test";
import { runNetwork, validateNetwork } from "../dist/network.js";

const step = (id, ...after) => ({ id, capability: id, after });
const graph = (...nodes) => ({
  name: "test-desk",
  timeoutMs: 5000,
  maxSteps: 16,
  maxTokens: 7,
  nodes,
  output: nodes.at(-1)?.id,
});
const one = graph(step("a"));
const fork = graph(step("a"), step("b"), step("join", "a", "b"));
const handlers = (entries) => new Map(Object.entries(entries));
const ok = async () => ({ text: "yes", tokens: 1 });

test("reject malformed or disconnected graphs, including extra fields and non-data properties", () => {
  let accessed = false;
  for (const value of [
    null,
    {},
    { ...one, extra: 1 },
    { ...one, version: 1 },
    { ...one, version: 2 },
    { ...one, name: "a--b" },
    { ...one, name: "x".repeat(65) },
    { ...one, output: "missing" },
    { ...one, nodes: [] },
    { ...one, nodes: Array(1) },
    { ...one, nodes: Array(17).fill(step("a")) },
    graph(step("A")),
    graph({ ...step("a"), capability: "a.b" }),
    graph({ ...step("a"), url: "private" }),
    graph({
      ...step("a"),
      get capability() {
        accessed = true;
        return "a";
      },
    }),
    graph(step("a"), step("a")),
    graph(step("a"), step("b")),
    graph(step("a", "a")),
    graph(step("a", "b"), step("b", "a")),
    graph(step("a", "unknown")),
    graph(step("a"), step("b", "a", "a")),
    graph({ ...step("a"), when: { node: "a", equals: "yes" } }),
    graph(step("a"), { ...step("b", "a"), when: { node: "a", equals: 2 } }),
  ])
    assert.throws(() => validateNetwork(value), TypeError);
  assert.equal(accessed, false);
  for (const [key, max] of Object.entries({
    maxSteps: 16,
    maxTokens: 16384,
    timeoutMs: 60000,
  })) {
    for (const n of [0, 1.5, max + 1, "1", Infinity])
      assert.throws(() => validateNetwork({ ...one, [key]: n }), TypeError);
    for (const n of [1, max])
      assert.equal(validateNetwork({ ...one, [key]: n })[key], n);
  }
});

test("preflight registry, input and wave budgets before dispatch", async () => {
  let calls = 0;
  const spy = async () => {
    calls++;
    return ok();
  };
  const all = handlers({ a: spy, b: spy, join: spy });
  await assert.rejects(
    runNetwork(fork, "", handlers({ a: spy, b: spy })),
    /capability/,
  );
  await assert.rejects(runNetwork(fork, "x".repeat(16385), all), /input/);
  for (const key of ["maxSteps", "maxTokens"])
    await assert.rejects(runNetwork({ ...fork, [key]: 1 }, "", all), /budget/);
  assert.equal(calls, 0);
});

test("reject malformed handler output, overflow and private errors without disclosing details", async () => {
  for (const result of [
    null,
    { text: "x".repeat(16385), tokens: 0 },
    { text: null, tokens: 0 },
    ...[8, -1, 1.5, NaN, "1"].map((tokens) => ({ text: "yes", tokens })),
  ]) {
    await assert.rejects(
      runNetwork(one, "", handlers({ a: async () => result })),
      /result/,
    );
  }
  const events = [];
  let signal;
  await assert.rejects(
    runNetwork(
      fork,
      "secret",
      handlers({
        a: async () => {
          throw Error("private");
        },
        b: async (ctx) => {
          signal = ctx.signal;
          return new Promise(() => {});
        },
        join: ok,
      }),
      { onEvent: (e) => events.push(e) },
    ),
    (e) => !String(e).includes("private") && !e.cause,
  );
  assert(signal.aborted);
  assert.deepEqual(
    events.map((e) => e.state),
    ["started", "started", "failed", "failed"],
  );
  assert(!JSON.stringify(events).includes("secret"));
});

test("time out pending work, suppress late completion and propagate cancellation", async () => {
  const events = [];
  let finish;
  const pending = handlers({
    a: () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  });
  await assert.rejects(
    runNetwork({ ...one, timeoutMs: 15 }, "", pending, {
      onEvent: (e) => events.push(e),
    }),
    { name: "TimeoutError" },
  );
  finish(await ok());
  await Promise.resolve();
  assert.deepEqual(
    events.map((e) => e.state),
    ["started", "failed"],
  );
  const controller = new AbortController();
  const run = runNetwork(one, "", pending, { signal: controller.signal });
  controller.abort("private");
  await assert.rejects(run, { name: "AbortError" });
  await assert.rejects(
    runNetwork(one, "", new Map([["a", ok]]), { signal: controller.signal }),
    { name: "AbortError" },
  );
});

test("parallel wave shares tokens and snapshots graph and handlers before awaiting", async () => {
  const events = [];
  const network = structuredClone(fork);
  let release;
  const first = new Promise((resolve) => {
    release = resolve;
  });
  const registry = handlers({
    a: async ({ maxTokens }) => {
      assert.equal(maxTokens, 4);
      await first;
      return ok();
    },
    b: async ({ maxTokens }) => {
      assert.equal(maxTokens, 3);
      release();
      return ok();
    },
    join: async ({ input, maxTokens, results }) => {
      assert.equal(input, "private");
      assert.equal(maxTokens, 5);
      assert.deepEqual({ ...results }, { a: "yes", b: "yes" });
      return { text: "answer", tokens: 5 };
    },
  });
  const run = runNetwork(network, "private", registry, {
    onEvent: (e) => events.push(e),
  });
  network.nodes[2].after = [];
  registry.clear();
  assert.deepEqual(await run, { output: "answer", steps: 3, tokens: 7 });
  assert.deepEqual(
    events.map((e) => e.state),
    ["started", "started", "completed", "completed", "started", "completed"],
  );
  for (const event of events) {
    assert.deepEqual(Object.keys(event).sort(), [
      "durationMs",
      "id",
      "state",
      "tokens",
    ]);
    assert(event.durationMs >= 0);
  }
});

test("skip unmatched and missing conditions, join with only direct successful inputs", async () => {
  const a = step("a");
  const b = { ...step("b", "a"), when: { node: "a", equals: "no" } };
  const c = { ...step("c", "b"), when: { node: "b", equals: "yes" } };
  const d = { ...step("d", "a"), when: { node: "a", equals: "yes" } };
  const events = [];
  const registry = handlers({
    a: ok,
    b: ok,
    c: ok,
    d: ok,
    join: async ({ results }) => {
      assert.deepEqual({ ...results }, { d: "yes" });
      return { text: "done", tokens: 0 };
    },
  });
  const network = graph(c, b, a, d, step("join", "c", "d"));
  assert.deepEqual(
    await runNetwork({ ...network, maxSteps: 3 }, "", registry, {
      onEvent: (e) => events.push(e),
    }),
    { output: "done", steps: 3, tokens: 2 },
  );
  assert.deepEqual(
    events.filter((e) => e.state === "skipped").map((e) => e.id),
    ["b", "c"],
  );
  await assert.rejects(runNetwork(graph(a, b), "", registry), /skipped/);
});
