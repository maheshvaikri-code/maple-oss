import assert from "node:assert/strict";
import { once } from "node:events";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { chromium } from "playwright";

const source = await readFile(new URL("../dist/outbox.js", import.meta.url));
const server = createServer(({ url }, response) => {
  if (url === "/")
    response.writeHead(200, { "Content-Type": "text/html" }).end("<!doctype html>");
  else if (url === "/outbox.js")
    response.writeHead(200, { "Content-Type": "text/javascript" }).end(source);
  else response.writeHead(404).end();
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
let browser;
try {
  browser = await chromium.launch({ channel: "chrome" });
  const context = await browser.newContext();
  const page = await context.newPage();
  const other = await context.newPage();
  const scope = "a".repeat(64);
  const job = {
    id: crypto.randomUUID(),
    kind: "summary",
    input: { values: [-1000000, 0, 1000000] },
  };
  const comparison = {
    id: crypto.randomUUID(),
    kind: "compare",
    input: {
      budgetCents: 1,
      maxDays: 365,
      offers: [{ cents: 100000000, days: 1, approved: false }],
    },
  };
  const receipt = crypto.randomUUID();
  async function init(tab, key = scope) {
    await tab.goto("http://127.0.0.1:" + server.address().port);
    await tab.evaluate(async (key) => {
      const { Outbox } = await import("/outbox.js");
      window.box = new Outbox(key);
    }, key);
  }
  const list = (tab) => tab.evaluate(() => window.box.list());
  const add = (tab, item) => tab.evaluate((item) => window.box.enqueue(item), item);
  await init(page);
  await init(other);
  for (const key of ["", scope.toUpperCase(), scope + "0", [scope]]) {
    await assert.rejects(
      page.evaluate(async (key) => {
        const { Outbox } = await import("/outbox.js");
        new Outbox(key);
      }, key),
      /scope/,
    );
  }
  for (const bad of [
    { ...job, id: "00000000-4000-1000-8000-000000000000" },
    { ...job, session: "forbidden" },
    { ...job, kind: "other" },
    ...[[], Array(257).fill(0), [0.25], [true], [1000001], [-1000001]].map((values) => ({
      ...job,
      input: { values },
    })),
    ...[
      { budgetCents: 0 },
      { maxDays: 366 },
      { offers: [] },
      { offers: Array(33).fill(comparison.input.offers[0]) },
      ...[{ approved: 0 }, { cents: 100000001 }, { days: 0 }, { name: "forbidden" }].map(
        (fields) => ({ offers: [{ ...comparison.input.offers[0], ...fields }] }),
      ),
    ].map((fields) => ({ ...comparison, input: { ...comparison.input, ...fields } })),
  ])
    await assert.rejects(add(page, bad), /Invalid/);
  await assert.rejects(
    page.evaluate(
      (job) => window.box.enqueue({ ...job, input: { values: new Array(1) } }),
      job,
    ),
    /Invalid/,
  );
  assert.deepEqual(await list(page), []);
  await Promise.all([add(page, job), add(other, job)]);
  await assert.rejects(add(other, { ...comparison, id: job.id }), /conflict/);
  await assert.rejects(
    page.evaluate(() =>
      window.box.sync(async (item) => {
        item.input.values.push(2);
        throw new Error("lost");
      }),
    ),
    /lost/,
  );
  for (const response of [{ receipt: "bad" }, { receipt, secret: "forbidden" }]) {
    await assert.rejects(
      page.evaluate((response) => window.box.sync(async () => response), response),
      /Invalid/,
    );
  }
  await init(page);
  assert.deepEqual(await list(page), [{ job, receipt: null }]);
  await init(other, "b".repeat(64));
  assert.deepEqual(await list(other), []);
  await init(other);
  const sync = (tab) =>
    tab.evaluate(async (receipt) => {
      const sent = [];
      await window.box.sync(async (item) => {
        sent.push(item);
        return { receipt };
      });
      return sent;
    }, receipt);
  assert.deepEqual(await sync(page), [job]);
  await add(other, job);
  assert.deepEqual(await sync(other), []);
  assert.deepEqual(await list(other), [{ job, receipt }]);
  await add(page, comparison);
  // Hold the response until a second tab deletes and re-enqueues the same job.
  const hold = () =>
    page.evaluate(() => {
      const { promise, resolve } = Promise.withResolvers();
      window.syncing = window.box.sync(
        () =>
          new Promise((finish) => {
            window.finish = finish;
            resolve();
          }),
      );
      return Promise.race([
        promise,
        window.syncing.then(() => {
          throw new Error("No dispatch");
        }),
      ]);
    });
  const finish = (value) =>
    page.evaluate((receipt) => {
      window.finish({ receipt });
      return window.syncing;
    }, value);
  await hold();
  await other.evaluate((id) => window.box.remove(id), comparison.id);
  await add(other, comparison);
  await finish(receipt);
  assert.deepEqual(await list(page), [
    { job, receipt },
    { job: comparison, receipt: null },
  ]);
  await hold();
  assert.deepEqual(await sync(other), [comparison]);
  await assert.rejects(finish(crypto.randomUUID()), /receipt conflict/);
  assert.deepEqual(await list(page), [
    { job, receipt },
    { job: comparison, receipt },
  ]);
  await page.evaluate(async (job) => {
    for (let i = 0; i < 97; i++) await window.box.enqueue({ ...job, id: crypto.randomUUID() });
  }, job);
  const results = await Promise.allSettled(
    [page, other].map((tab) => add(tab, { ...job, id: crypto.randomUUID() })),
  );
  assert.equal(results.filter((r) => r.status === "fulfilled").length, 1);
  assert.match(results.find((r) => r.status === "rejected").reason.message, /full/);
  assert.equal((await list(page)).length, 100);
  // Simulate an invalid stored record, bypassing enqueue.
  await other.evaluate(async (scope) => {
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open("maple-outbox-" + scope);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    const tx = db.transaction("jobs", "readwrite");
    const store = tx.objectStore("jobs");
    const cursor = store.openCursor();
    cursor.onsuccess = () =>
      cursor.result.update({ ...cursor.result.value, token: "forbidden" });
    await new Promise((resolve, reject) => {
      tx.oncomplete = resolve;
      tx.onabort = () => reject(tx.error);
    });
    db.close();
  }, scope);
  await assert.rejects(list(page), /Invalid/);
  await assert.rejects(
    page.evaluate(() =>
      window.box.sync(async () => {
        throw new Error("unexpected dispatch");
      }),
    ),
    /Invalid/,
  );
  console.log(
    "Outbox Chrome passed: validation, isolation, replay, concurrent tabs, capacity, tamper rejection",
  );
} finally {
  server.close();
  await browser?.close();
}
