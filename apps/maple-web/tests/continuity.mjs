import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright";

const network = await readFile(new URL("../dist/network.js", import.meta.url), "utf8");
const script = await readFile(new URL("../dist/continuity.js", import.meta.url), "utf8");
const origin = "http://127.0.0.1/";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const context = await browser.newContext();
  const errors = [];
  await context.route("**/*", (route) => {
    if (route.request().url() === origin)
      return route.fulfill({ contentType: "text/html", body: "<!doctype html>" });
    if (route.request().url() === origin + "continuity.js")
      return route.fulfill({ contentType: "application/javascript", body: script });
    if (route.request().url() === origin + "network.js")
      return route.fulfill({ contentType: "application/javascript", body: network });
    errors.push(route.request().url());
    return route.abort();
  });
  async function open() {
    const page = await context.newPage();
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(origin);
    await page.evaluate(async () => {
      const { Continuity } = await import("/continuity.js");
      window.check = (ok, reason) => {
        if (!ok) throw Error(reason);
      };
      window.reject = async (action) => {
        try {
          await action();
        } catch {
          return;
        }
        throw Error("unexpected success: " + action);
      };
      window.id = () => crypto.randomUUID();
      window.step = (id, after = []) => ({ id, capability: "route", after });
      window.graph = {
        maxSteps: 3,
        name: "desk",
        nodes: [step("left"), step("right"), step("end", ["left", "right"])],
        output: "end",
        maxTokens: 5,
        timeoutMs: 2000,
      };
      window.single = { ...graph, nodes: [step("end")] };
      window.engine = (
        scope = "alice",
        handler = async ({ input }) => ({ text: input, tokens: 1 }),
        hooks = [],
      ) => new Continuity(scope, new Map([["route", handler]]), hooks);
    });
    return page;
  }
  const first = await open();
  await context.setOffline(true);
  const key = await first.evaluate(async () => {
    for (const name of ["", "bad scope", "x".repeat(129)]) await reject(() => engine(name));
    const db = engine();
    const wide = (n) => {
      const roots = Array.from({ length: n - 1 }, (_, i) => step("root" + i));
      return {
        ...graph,
        maxSteps: 64,
        maxTokens: 65536,
        timeoutMs: 60000,
        nodes: [
          ...roots,
          step(
            "end",
            roots.map((r) => r.id),
          ),
        ],
      };
    };
    let getterCalled = false;
    for (const invalid of [
      {
        ...graph,
        get name() {
          getterCalled = true;
          return "desk";
        },
      },
      { ...graph, version: 1 },
      { ...graph, version: 2 },
      { ...graph, maxSteps: 0 },
      { ...graph, maxSteps: 65 },
      { ...graph, token: "bad" },
      { ...graph, maxTokens: 0 },
      { ...graph, maxTokens: 65537 },
      { ...graph, timeoutMs: 60001 },
      { ...graph, timeoutMs: 0.1 },
      { ...graph, output: "left" },
      { ...graph, nodes: [] },
      wide(65),
      { ...graph, nodes: [step("end", ["end"])] },
      { ...graph, nodes: [step("end", ["missing"])] },
      { ...graph, nodes: [step("end"), step("end")] },
      { ...graph, nodes: [{ ...step("end"), capability: "unknown" }] },
      { ...graph, nodes: [step("left"), step("end", ["left", "left"])] },
      { ...graph, nodes: [{ ...step("end"), when: { node: "left", equals: "a" } }] },
    ])
      await reject(() => db.create(id(), invalid, "a"));
    await reject(() => db.create(id(), graph, "a".repeat(4097)));
    await reject(() => db.create("invalid", graph, "a"));
    check(!(await db.list()).length, "invalid rows persisted");
    check(!getterCalled, "graph getter executed");
    const { validateNetwork, runNetwork } = await import("/network.js");
    const shared = engine("shared");
    const sharedKey = id();
    const parsed = validateNetwork(graph);
    const saved = await shared.create(sharedKey, parsed, "sample");
    check(JSON.stringify(saved.graph) === JSON.stringify(parsed), "graph drift");
    const direct = await runNetwork(saved.graph, "sample", new Map([
      ["route", async ({ input }) => ({ text: input, tokens: 1 })],
    ]));
    await shared.advance(sharedKey);
    const finished = await shared.advance(sharedKey);
    check(finished.frames.length === direct.steps && finished.frames.at(-1).text === direct.output,
      "execution mismatch");
    let dispatches = 0;
    const tight = engine("tight", async () => { dispatches++; return { text: "x", tokens: 1 }; });
    for (const maxSteps of [1, 2]) {
      const run = id();
      await tight.create(run, { ...graph, maxSteps }, "x");
      if (maxSteps === 2) await tight.advance(run);
      check((await tight.advance(run)).status === "held", "step limit ignored");
      check(dispatches === (maxSteps === 1 ? 0 : 2), "excess dispatch");
    }
    const signals = [];
    const limit = engine("x".repeat(128), async ({ input, signal }) => {
      signals.push(signal);
      return { text: input, tokens: 1 };
    });
    const max = id();
    const input = "a".repeat(4096);
    await limit.create(max, wide(64), input);
    await limit.advance(max);
    const complete = await limit.advance(max);
    check(complete.status === "complete" && complete.frames.length === 64, "valid graph rejected");
    check(
      signals.every((signal) => !signal.aborted),
      "cancelled successful skill",
    );
    const writes = await Promise.allSettled(
      Array.from({ length: 100 }, () => limit.create(id(), single, "a")),
    );
    check(
      writes.filter((r) => r.status === "fulfilled").length === 99 &&
        (await limit.list()).length === 100,
      "capacity race",
    );
    check(
      (await limit.create(max, wide(64), input)).status === "complete",
      "idempotent create at capacity",
    );
    const key = id();
    const mutable = structuredClone(graph);
    const created = db.create(key, mutable, "delivery");
    mutable.nodes[0].id = "bad";
    (await created).graph.nodes.length = 0;
    await db.create(key, graph, "delivery");
    await reject(() => db.create(key, graph, "billing"));
    await reject(() => db.create(key, single, "delivery"));
    await reject(() => db.branch(key, id()));
    let sent = false;
    await reject(() =>
      db.sync(key, async () => {
        sent = true;
        return "remote";
      }),
    );
    check(!sent, "incomplete run sent");
    check((await db.list()).length === 1, "duplicate row");
    check(!(await engine("bob").list()).length, "scope leak");
    await reject(() => engine("bob").get(key));
    const calls = [];
    const both = Promise.withResolvers();
    const runner = engine("alice", async ({ maxTokens }) => {
      calls.push(maxTokens);
      if (calls.length === 2) both.resolve();
      await both.promise;
      return { text: String(maxTokens), tokens: 1 };
    });
    const results = await Promise.allSettled([runner.advance(key), runner.advance(key)]);
    check(results.filter((r) => r.status === "fulfilled").length === 1, "double claim");
    check(
      calls.join() === "3,2" && (await db.get(key)).status === "ready",
      "wave did not run concurrently",
    );
    return key;
  });
  await first.close();
  // Test assets are supplied in memory. No reconnect between page contexts.
  const second = await open();
  const third = await open();
  await second.evaluate(async (key) => {
    check(navigator.onLine === false, "expected offline recovery");
    const db = engine("alice", async ({ input, results, maxTokens }) => {
      check(
        results.left === "3" &&
          results.right === "2" &&
          Object.isFrozen(results) &&
          maxTokens === 3,
        "wrong dependencies",
      );
      return { text: input, tokens: maxTokens };
    });
    check((await db.get(key)).frames.length === 2, "missing committed wave");
    const result = await db.advance(key);
    check(result.status === "complete" && result.frames.length === 3, "restore");
    await reject(() =>
      db.sync(key, async (...args) => {
        window.lost = args;
        throw Error("reply lost");
      }),
    );
    check(
      (await db.get(key)).status === "complete" &&
        lost.join() === [key, "delivery", "delivery"].join(),
      "reply loss",
    );
    await reject(() => db.sync(key, async () => ""));
  }, key);
  await context.setOffline(false);
  const sends = await Promise.all(
    [second, third].map((page) =>
      page.evaluate(async (key) => {
        const db = engine();
        let count = 0;
        const send = async (...args) => {
          check(args.join() === [key, "delivery", "delivery"].join(), "retry mismatch");
          count++;
          return "remote";
        };
        check((await db.sync(key, send)).remote === "remote", "receipt");
        check((await db.sync(key, send)).status === "synced", "resend");
        return count;
      }, key),
    ),
  );
  assert.equal(sends[0] + sends[1], 1);
  const pending = await second.evaluate(async (key) => {
    const db = engine();
    const branch = await db.branch(key, id());
    check(
      branch.parent === key && branch.frames.length === 0 && branch.status === "ready",
      "branch",
    );
    const pending = id();
    await db.create(pending, { ...single, timeoutMs: 60000 }, "access");
    const started = Promise.withResolvers();
    window.running = engine("alice", async () => {
      started.resolve();
      return new Promise(() => {});
    }).advance(pending);
    await started.promise;
    return pending;
  }, key);
  await second.close();
  await third.evaluate(async (key) => {
    const db = engine();
    check((await db.get(key)).status === "running", "claim lost");
    await reject(() => db.advance(key));
    await reject(() => db.branch(key, id()));
    for (const failure of ["before", "after", "throw", "tokens", "length", "timeout", "budget"]) {
      let calls = 0,
        aborted = false;
      const runner = engine(
        "alice",
        async ({ signal }) => {
          calls++;
          if (failure === "throw") throw Error("private");
          if (failure === "timeout") {
            signal.onabort = () => (aborted = true);
            return new Promise(() => {});
          }
          return {
            text: failure === "length" ? "a".repeat(4097) : "private",
            tokens: failure === "tokens" ? 6 : 1,
          };
        },
        [(stage) => stage !== failure],
      );
      const run = id();
      await runner.create(
        run,
        failure === "budget"
          ? { ...graph, maxTokens: 1 }
          : { ...single, timeoutMs: failure === "timeout" ? 10 : 2000 },
        "delivery",
      );
      const result = await runner.advance(run);
      check(result.status === "held" && !result.frames.length, "unsafe result " + failure);
      await reject(() => runner.advance(run));
      check(calls === Number(!["before", "budget"].includes(failure)), failure);
      if (failure === "timeout") check(aborted, "timeout signal");
    }
    const sibling = id();
    let cancelled = false;
    await db.create(sibling, graph, "delivery");
    const failing = engine("alice", async ({ maxTokens, signal }) => {
      if (maxTokens === 3) throw Error("failed sibling");
      signal.onabort = () => (cancelled = true);
      return new Promise(() => {});
    });
    check((await failing.advance(sibling)).status === "held" && cancelled, "sibling cancellation");
    const run = id();
    const conditional = {
      ...step("middle", ["left"]),
      when: { node: "left", equals: "different" },
    };
    await db.create(
      run,
      { ...graph, maxSteps: 2, nodes: [step("left"), conditional, step("end", ["middle"])] },
      "access",
    );
    await db.advance(run);
    const done = await db.advance(run);
    check(
      done.status === "complete" && done.frames.map((f) => f.id).join() === "left,end",
      "skipped dependency",
    );
    const opened = indexedDB.open("maple-continuity-alice");
    await new Promise((resolve, reject) => {
      opened.onsuccess = () => {
        const tx = opened.result.transaction("runs", "readwrite");
        tx.oncomplete = () => {
          opened.result.close();
          resolve();
        };
        tx.onabort = () => reject(tx.error);
        done.frames.pop();
        tx.objectStore("runs").put(done);
      };
      opened.onerror = () => reject(opened.error);
    });
    await reject(() => db.get(run));
    await reject(() => db.list());
    await reject(() => db.sync(run, async () => "fake"));
  }, pending);
  assert.deepEqual(errors, []);
  console.log(
    "Continuity Chrome PASS · offline restore, claim races, hooks, limits, branches, sync retries, isolation and corrupt state",
  );
} finally {
  await browser.close();
}
