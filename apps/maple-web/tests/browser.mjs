import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { chromium } from "playwright";
import { start } from "../serve.mjs";

const server = await start(0);
const origin = "http://127.0.0.1:" + server.address().port;
let browser;
try {
  browser = await chromium.launch({ channel: "chrome", headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  page.setDefaultTimeout(6000);
  const errors = [],
    external = [],
    workers = [];
  page.on("pageerror", (err) => errors.push(err.message));
  page.on("response", (res) => {
    if (!res.ok()) errors.push(res.url());
  });
  page.on("request", (req) => {
    if (new URL(req.url()).origin !== origin) external.push(req.url());
  });
  page.on("worker", (worker) => workers.push(worker.url()));
  const visible = (selector, text) =>
    page.locator(selector).filter({ hasText: text }).waitFor();
  await page.goto(origin);
  await visible("#winner", "Northstar Supply");
  const marker = page.locator("#maple-offers");
  assert.match(await marker.getAttribute("data-run-id"), /^[0-9a-f-]{36}$/);
  assert.equal(await marker.getAttribute("data-winner"), "0");
  assert.equal(workers.length, 3);
  if (process.env.MAPLE_SCREENSHOT)
    await page.screenshot({ path: process.env.MAPLE_SCREENSHOT, fullPage: true });
  await page.fill("#name0", "PrivateSupplier");
  await visible("#winner", "Ready to compare");
  assert.equal(await page.isDisabled("#export"), true);
  assert.equal(await marker.getAttribute("data-run-id"), null);
  assert.equal(await marker.getAttribute("data-winner"), null);
  await page.fill("#budget", "3800");
  await page.click("#run");
  await visible("#winner", "No match");
  assert.equal(await marker.getAttribute("data-winner"), "none");
  await page.click("#save");
  await visible("#notice", "Inputs saved");
  await page.reload();
  await visible("#winner", "Northstar Supply");
  await page.click("#restore");
  await visible("#notice", "Inputs restored");
  assert.equal(await page.inputValue("#name0"), "PrivateSupplier");
  await page.click("#run");
  await visible("#winner", "No match");
  assert.equal(await page.textContent("#notice"), "");
  await page.fill("#maxDays", "12");
  await page.fill("#budget", "4500");
  await page.click("#run");
  await visible("#winner", "Apex Industrial");
  const downloading = page.waitForEvent("download");
  await page.click("#export");
  const download = await downloading;
  const exported = JSON.parse(await readFile(await download.path(), "utf8"));
  assert.equal(exported.length, 4);
  assert.ok(!JSON.stringify(exported).includes("PrivateSupplier"));
  page.once("dialog", async (dialog) => {
    await dialog.accept();
  });
  await page.click("#clear");
  await visible("#notice", "Saved inputs cleared");
  const handoff = await page.evaluate(async () => {
    const { compare } = await import("/dist/runtime.js");
    const { observations, restore } = await import("/dist/local.js");
    if ((await restore()) !== null) throw new Error("Clear failed");
    const request = {
      offers: [
        { name: "PrivateSupplier", cents: 125050, days: 7, approved: true },
        { name: "Second", cents: 125050, days: 5, approved: true },
      ],
      budgetCents: 125050,
      maxDays: 7,
    };
    const run = await compare(request);
    if (run.winner !== 1) throw new Error("Tie was not broken by lead time");
    const controller = new AbortController();
    const pending = compare(request, { signal: controller.signal });
    controller.abort();
    if (
      await pending.then(
        () => true,
        () => false,
      )
    )
      throw new Error("Cancellation ignored");
    return { run, events: observations(run) };
  });
  execFileSync(process.env.PYTHON || "python3", ["tests/core_interop.py"], {
    input: JSON.stringify(handoff),
    env: { ...process.env, PYTHONPATH: "../.." },
    stdio: ["pipe", "inherit", "inherit"],
    timeout: 15000,
  });
  const rejected = await page.evaluate(async () => {
    const { restore, clear } = await import("/dist/local.js");
    await new Promise((resolve, reject) => {
      const open = indexedDB.open("maple-web", 1);
      open.onsuccess = () => {
        const db = open.result;
        const tx = db.transaction("checkpoints", "readwrite");
        tx.objectStore("checkpoints").put({ version: 2, request: {} }, "current");
        tx.oncomplete = () => {
          db.close();
          resolve();
        };
        tx.onabort = () => reject(tx.error);
      };
      open.onerror = () => reject(open.error);
    });
    const refused = await restore().then(
      () => false,
      () => true,
    );
    await clear();
    return refused;
  });
  assert.equal(rejected, true);
  await page.fill("#name0", "<em>Escaped supplier</em>");
  await page.fill("#maxDays", "7");
  await page.focus("#run");
  await page.keyboard.press("Enter");
  await visible("#winner", "<em>Escaped supplier</em>");
  assert.equal(await page.locator("#winner em").count(), 0);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await visible("#winner", "Northstar Supply");
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  if (process.env.MAPLE_MOBILE)
    await page.screenshot({ path: process.env.MAPLE_MOBILE, fullPage: true });
  await page.setViewportSize({ width: 320, height: 550 });
  const bot = (key) => page.locator('[data-bot="' + key + '"]');
  await bot("toggle").click();
  assert.equal(await bot("token").count(), 0);
  assert.equal(await bot("route").count(), 0);
  assert.equal(await bot("submit").count(), 0);
  await bot("question").fill("How do I save?");
  await bot("question").press("Enter");
  assert.match(await bot("answer").innerText(), /including supplier names/);
  assert.ok(await bot("panel").evaluate((el) => el.scrollWidth <= el.clientWidth));
  await page.keyboard.press("Escape");
  assert.ok(await bot("toggle").evaluate((el) => document.activeElement === el));
  const prior = workers.length;
  await page.goto(origin + "/desk");
  assert.ok(await page.isHidden("#pair"));
  await page.click("#calculate");
  await visible("#local", "Sum 120");
  assert.equal(workers.length - prior, 2);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.fill("#values", "0,,1");
  await page.click("#calculate");
  await visible("#local", "Check the number list");
  assert.deepEqual(external, []);
  assert.deepEqual(errors, []);
  console.log(
    "Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.",
  );
} finally {
  await browser?.close();
  server.close();
}
