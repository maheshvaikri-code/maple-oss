import { adapters } from "./connected-network.mjs";
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { once } from "node:events";
import { chromium } from "playwright";

const dir = await mkdtemp(join(tmpdir(), "maple-browser-"));
const cli = (...args) =>
  execFileSync(process.execPath, ["deploy.mjs", ...args], {
    cwd: process.cwd(),
    timeout: 10000,
    stdio: "pipe",
  });
const keys = join(dir, "keys"),
  project = join(dir, "project"),
  out = join(dir, "site");
const pin = join(keys, "public.pem");
let browser, server;
try {
  cli("keygen", keys);
  cli("init", project);
  cli("validate", project);
  cli("build", project, out, "--key", join(keys, "private.pem"));
  cli("verify", out, "--public", pin);
  server = spawn(
    process.execPath,
    ["deploy.mjs", "serve", out, "--public", pin, "--port", "0"],
    { stdio: ["ignore", "pipe", "inherit"] },
  );
  const url = await new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(Error("No listener")), 5000);
    server.once("exit", () => {
      clearTimeout(t);
      reject(Error("Server exited"));
    });
    server.stdout.once("data", (data) => {
      clearTimeout(t);
      resolve(String(data).trim());
    });
  });
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+\/$/);
  browser = await chromium.launch({ channel: "chrome" });
  const page = await browser.newPage();
  page.setDefaultTimeout(10000);
  const issues = [];
  page.on("pageerror", (e) => issues.push(e.message));
  page.on("request", (req) => {
    if (!req.url().startsWith(url)) issues.push(req.url());
  });
  page.on("console", (msg) => {
    if (msg.type() === "error") issues.push(msg.text());
  });
  await page.goto(url);
  const run = page.locator("#run"),
    ticket = page.locator("#ticket"),
    output = page.locator("#result");
  await page.waitForSelector("#run:enabled");
  assert.equal(await page.locator("#nodes li").count(), 3);
  await ticket.fill("My card was charged twice");
  await run.press("Enter");
  await page.waitForSelector('[data-state="success"]');
  assert.match(await output.innerText(), /billing/i);
  assert.equal(
    await page.locator('#nodes li[data-status="completed"]').count(),
    3,
  );
  const download = page.waitForEvent("download");
  await page.click("#export");
  const data = await readFile(await (await download).path(), "utf8");
  assert.doesNotMatch(data, /card|charged|billing/i);
  const events = data
    .trim()
    .split("\n")
    .map((s) => JSON.parse(s));
  assert.deepEqual(events.map((e) => e.kind).sort(), [
    "agent",
    "agent",
    "agent",
    "workflow",
  ]);
  assert.equal(new Set(events.map((e) => e.trace_id)).size, 1);
  assert.ok(events.every((e) => e.status === "ok"));
  if (process.env.MAPLE_NETWORK_EVIDENCE)
    await writeFile(process.env.MAPLE_NETWORK_EVIDENCE, data, {
      flag: "wx",
      mode: 0o600,
    });
  if (process.env.MAPLE_NETWORK_SCREEN)
    await page.screenshot({
      path: process.env.MAPLE_NETWORK_SCREEN,
      fullPage: true,
    });
  await ticket.fill("Reset password <img src=x onerror=alert(1)>");
  await run.click();
  await page.waitForSelector('[data-state="success"]');
  assert.equal(await page.locator("#result img").count(), 0);
  assert.match(await output.innerText(), /access/i);
  await ticket.fill("violet zebra");
  await run.click();
  await page.waitForSelector('[data-state="success"]');
  assert.match(await output.innerText(), /review/i);
  await page.setViewportSize({ width: 320, height: 690 });
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
    true,
  );
  await page.evaluate(() => {
    document.getElementById("run").click();
    document.getElementById("cancel").click();
  });
  await page.waitForSelector('[data-state="cancelled"]');
  assert.equal(await output.innerText(), "");
  await page.click("#clear");
  assert.equal(await ticket.inputValue(), "");
  assert.ok(await page.locator("#export").isDisabled());
  await page.reload();
  assert.doesNotMatch(await ticket.inputValue(), /zebra/);
  await adapters(page);
  assert.deepEqual(issues, []);
  console.log(
    "Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.",
  );
} finally {
  await browser?.close();
  if (server && server.exitCode === null && !server.signalCode) {
    const done = once(server, "exit");
    server.kill();
    await done;
  }
  await rm(dir, { recursive: true, force: true });
}
