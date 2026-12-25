import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright";
import { start } from "../serve.mjs";

const server = await start(0);
const origin = "http://127.0.0.1:" + server.address().port;
let browser;
try {
  browser = await chromium.launch({ channel: "chrome" });
  const page = await browser.newPage({ viewport: { width: 320, height: 680 } });
  page.setDefaultTimeout(5000);
  const violations = [];
  page.on("pageerror", (err) => violations.push(err.message));
  page.on("request", (req) => {
    if (new URL(req.url()).origin !== origin || ["fetch", "xhr"].includes(req.resourceType()))
      violations.push(req.url());
  });
  const count = async (n) =>
    page
      .locator("#observe-count")
      .filter({ hasText: new RegExp("^" + n + "$") })
      .waitFor();
  const expand = async () => page.locator("#observe-toggle").press("Enter");
  const fits = async () =>
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  async function download(id = "#observe-export") {
    const event = page.waitForEvent("download");
    await page.locator(id).press("Enter");
    const raw = await readFile(await (await event).path(), "utf8");
    assert.doesNotMatch(
      raw,
      /PrivateSupplier|secret-ticket|budgetCents|approved|12345678|token|scores|error details/,
    );
    return JSON.parse(raw);
  }
  await page.goto(origin);
  await count(1);
  await expand();
  const initial = (await download()).traces[0];
  const core = await download("#export");
  assert.equal(core.length, 4);
  assert.ok(core.every((e) => e.trace_id === initial.id));
  assert.equal(initial.grade, "pass");
  assert.deepEqual(
    initial.spans.map((s) => s.agent),
    ["cost", "delivery", "policy"],
  );
  assert.ok(initial.spans.every((s) => s.durationMs >= 0 && s.grade === "pass"));
  await fits();
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page.locator("#observe-clear").click({ trial: true, timeout: 1200 });
  await page.fill("#name0", "PrivateSupplier");
  await page.fill("#budget", "123456.78");
  await page.fill("#maxDays", "1");
  await page.click("#run");
  await count(2);
  await page.evaluate(() => {
    document.querySelector("#run").click();
    document.querySelector("#cancel").click();
  });
  await count(3);
  for (const [index, name] of ["TimeoutError", "Error"].entries()) {
    await page.evaluate((name) => {
      const original = window.Worker;
      try {
        window.Worker = class {
          constructor() {
            throw new DOMException("error details", name);
          }
        };
        document.querySelector("#run").click();
      } finally {
        window.Worker = original;
      }
    }, name);
    await count(index + 4);
  }
  const report = await download();
  assert.deepEqual(
    report.traces.map((t) => t.status),
    ["failed", "timeout", "cancelled", "miss", "ok"],
  );
  assert.equal(report.traces[3].grade, "pass");
  assert.equal(report.metrics.evaluated, 2);
  assert.equal(report.metrics.failures, 2);
  assert.equal(report.metrics.cancelled, 1);
  await page.locator("#observe-runs button").last().press("Enter");
  assert.ok((await page.innerText("#observe-trace")).includes(initial.id));
  await page.evaluate(() => {
    document.querySelector("#run").click();
    document.querySelector("#observe-clear").click();
  });
  await page.locator("#winner").filter({ hasText: "No match" }).waitFor();
  await count(0);
  assert.ok(await page.isDisabled("#observe-export"));
  await page.reload();
  await count(1);
  await page.goto(origin + "/desk");
  await expand();
  await count(0);
  await page.click("#calculate");
  await count(1);
  await page.selectOption("#backend", "wasm");
  await page.fill("#ticket", "Track package secret-ticket");
  await page.click("#classify");
  await count(2);
  await page.fill("#ticket", "zzzzzzzz");
  await page.click("#classify");
  await count(3);
  await page.evaluate(() => {
    document.querySelector("#classify").click();
    document.querySelector("#ticket").dispatchEvent(new Event("input"));
  });
  await count(4);
  const desk = await download();
  assert.deepEqual(
    desk.traces.map((t) => t.status),
    ["cancelled", "review", "ok", "ok"],
  );
  assert.equal(desk.metrics.evaluated, 1);
  assert.equal(desk.traces[1].grade, "unscored");
  assert.equal(desk.traces[2].spans[0].agent, "wasm");
  assert.deepEqual(
    desk.traces[3].spans.map((s) => s.agent),
    ["sum", "bounds"],
  );
  await fits();
  // A diagnostic failure must never change the workflow outcome.
  await page.evaluate(() => {
    window.structuredClone = () => {
      throw new Error("error details");
    };
  });
  await page.fill("#values", "7,8");
  await page.click("#calculate");
  await page.locator("#local").filter({ hasText: "Sum 15" }).waitFor();
  await page.locator("#observe").filter({ hasText: "unavailable" }).waitFor();
  await page.fill("#values", "1,2");
  await page.click("#calculate");
  await page.locator("#local").filter({ hasText: "Sum 3" }).waitFor();
  // A host that lacks the optional panel must still run its workers.
  await page.route(origin + "/desk", async (route) => {
    const response = await route.fetch();
    const body = (await response.text()).replace('<div id="observe"></div>', "");
    await route.fulfill({ response, body });
  });
  await page.reload();
  assert.equal(await page.locator("#observe").count(), 0);
  await page.click("#calculate");
  await page.locator("#local").filter({ hasText: "Sum 120" }).waitFor();
  assert.deepEqual(violations, []);
  console.log(
    "Observe passed: Core trace correlation, no-match, cancellation, timeout, failure, clear during run, reload, summary, WASM, review, keyboard, 320px and local-only requests.",
  );
} finally {
  await browser?.close();
  server.close();
}
