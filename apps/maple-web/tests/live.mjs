import { parseArgs } from "node:util";
import { createHash } from "node:crypto";
import { mkdir } from "node:fs/promises";
import { snapshot } from "../deploy.mjs";
import { boundaries } from "./live-boundaries.mjs";
import { strict as assert } from "node:assert";
import { execFileSync } from "node:child_process";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { launchLab } from "../lab.mjs";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: { public: { type: "string" } },
});
if (positionals.length !== (values.public ? 1 : 0))
  throw Error("Expected SITE --public PIN or no arguments");
const dir = await mkdtemp(join(tmpdir(), "maple-https-"));
const site = join(dir, "site"),
  project = join(dir, "project"),
  keys = join(dir, "keys"),
  pin = values.public ?? join(keys, "public.pem");
const qwen = process.env.MAPLE_TEST_NETWORK_QWEN === "1";
const cli = (...args) =>
  execFileSync(process.execPath, ["deploy.mjs", ...args], {
    timeout: 10000,
    stdio: "pipe",
  });
let lab, browser;
try {
  if (values.public) {
    const candidate = await snapshot(positionals[0], pin);
    await mkdir(site);
    for (const [name, data] of candidate)
      await writeFile(join(site, name), data, { flag: "wx" });
  } else {
    cli("keygen", keys);
    cli("init", project);
    cli("build", project, site, "--key", join(keys, "private.pem"));
  }
  const hash = createHash("sha256")
    .update((await snapshot(site, pin)).get("integrity.json"))
    .digest("hex");
  await assert.rejects(launchLab(site, undefined));
  lab = await launchLab(site, pin, { qwen });
  const { origin, peerOrigin, mcpOrigin, spki } = lab;
  assert.equal(
    new Set([origin, peerOrigin, mcpOrigin].map((s) => new URL(s).hostname))
      .size,
    3,
  );
  assert.ok(
    [origin, peerOrigin, mcpOrigin].every(
      (o) =>
        o.startsWith("https://") && new URL(o).hostname.endsWith(".localhost"),
    ),
  );
  await boundaries(lab);
  browser = await chromium.launch({
    channel: "chrome",
    args: [
      "--ignore-certificate-errors-spki-list=" + spki,
      "--no-proxy-server",
    ],
  });
  const page = await browser.newPage({ viewport: { width: 360, height: 760 } });
  const errors = [],
    requests = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (![origin, peerOrigin, mcpOrigin].includes(url.origin))
      errors.push(url.origin);
    if (r.method() === "POST")
      requests.push([url.origin, url.pathname, r.postData()]);
  });
  const response = await page.goto(origin + "/");
  assert.equal(response.status(), 200);
  const headers = response.headers();
  assert.match(headers["content-security-policy"], /frame-ancestors 'none'/);
  assert.ok(headers["content-security-policy"].includes(peerOrigin));
  assert.ok(headers["content-security-policy"].includes(mcpOrigin));
  assert.equal(headers["x-content-type-options"], "nosniff");
  const select = page.getByLabel("Category", { exact: true });
  await select.waitFor({ timeout: 6000 });
  assert.equal(requests.length, 0);
  await page.getByRole("button", { name: "Review request" }).press("Enter");
  assert.equal(await select.getAttribute("aria-invalid"), "true");
  await prepare();
  await page.click("#reset");
  assert.equal(requests.length, 0);
  async function repeatEnter() {
    const count = requests.length;
    await page.keyboard.down("Enter");
    await page.keyboard.down("Enter");
    await page.keyboard.up("Enter");
    assert.equal(
      await page
        .locator("#state")
        .evaluate((el) => el === document.activeElement),
      true,
    );
    assert.equal(requests.length, count);
  }
  async function prepare() {
    await select.selectOption({ label: "Billing" });
    await page.getByRole("button", { name: "Review request" }).press("Enter");
    await page.locator("#allow").waitFor({ state: "visible", timeout: 3000 });
    await repeatEnter();
  }
  await prepare();
  assert.equal(requests.length, 0);
  await page.click("#deny");
  await page.waitForSelector('[data-state="denied"]');
  assert.equal(requests.length, 0);
  await page.click("#reset");
  await prepare();
  await page.click("#allow");
  await page.waitForSelector('[data-state="tool"]');
  await repeatEnter();
  assert.equal(requests.filter((r) => r[0] === peerOrigin).length, 1);
  assert.equal(requests.filter((r) => r[0] === mcpOrigin).length, 3);
  await page.click("#deny");
  await page.waitForSelector('[data-state="denied"]');
  assert.ok(!requests.some((r) => r[2]?.includes("tools/call")));
  await page.click("#reset");
  await prepare();
  await page.click("#allow");
  await page.waitForSelector('[data-state="tool"]');
  await page.click("#allow");
  await page.waitForSelector('[data-state="ready"]');
  assert.equal(requests.filter((r) => r[2]?.includes("tools/call")).length, 1);
  assert.match(await page.locator("#evidence").innerText(), /invoice/i);
  assert.equal(requests.filter((r) => r[0] === origin).length, 0);
  if (qwen) {
    await page.click("#generate");
    await page.waitForSelector('[data-state="complete"]', { timeout: 40000 });
    const draft = await page.locator("#draft").innerText();
    assert.ok(draft.trim().length > 0);
    assert.doesNotMatch(draft, /think>|<think/i);
    assert.equal(requests.filter((r) => r[0] === origin).length, 1);
    console.log(
      "Live Qwen stream completed",
      await page.locator("#usage").innerText(),
    );
  } else assert.equal(await page.locator("#generate").isVisible(), false);
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
    true,
  );
  if (process.env.MAPLE_LIVE_SCREEN)
    await page.screenshot({
      path: process.env.MAPLE_LIVE_SCREEN,
      fullPage: true,
    });
  await page.click("#reset");
  assert.equal(await page.locator("#draft").innerText(), "");
  assert.equal(await page.locator("#evidence").innerText(), "");
  if (qwen) {
    async function again() {
      await prepare();
      await page.click("#allow");
      await page.waitForSelector('[data-state="tool"]');
      await page.click("#allow");
      await page.waitForSelector('[data-state="ready"]');
      await page.click("#generate");
    }
    const chunk = {
      id: "partial",
      object: "chat.completion.chunk",
      model: "qwen3-8b",
      choices: [
        { index: 0, delta: { content: "unfinished" }, finish_reason: null },
      ],
    };
    await page.route(
      origin + "/draft",
      (route) =>
        route.fulfill({
          contentType: "text/event-stream",
          body: "data: " + JSON.stringify(chunk) + "\n\n",
        }),
      { times: 1 },
    );
    await again();
    await page.waitForSelector('[data-state="error"]');
    assert.equal(await page.locator("#draft").innerText(), "");
    await page.click("#reset");
    let release;
    const pending = new Promise((resolve) => {
      release = resolve;
    });
    await page.route(
      origin + "/draft",
      async (route) => {
        await pending;
        await route.abort();
      },
      { times: 1 },
    );
    const sent = page.waitForRequest(origin + "/draft");
    await again();
    await sent;
    await page.click("#cancelLive");
    release();
    await page.waitForSelector('[data-state="cancelled"]');
    assert.equal(await page.locator("#draft").innerText(), "");
    assert.equal(await page.locator("#evidence").innerText(), "");
    console.log("Interrupted and cancelled drafts cleared.");
  }
  assert.deepEqual(errors, []);
  console.log(
    "Local HTTPS passed: three origins, consent and denial, signed peer, real MCP session, mobile width, reset.",
  );
  await lab.close();
  lab = undefined;
  await writeFile(join(site, "live.js"), "tampered");
  await assert.rejects(launchLab(site, pin));
  console.log("Modified client rejected before service start.");
  console.log(
    "Qualified local HTTPS manifest SHA-256",
    hash,
    qwen ? "Qwen exercised" : "Qwen disabled",
  );
} finally {
  await browser?.close();
  await lab?.close();
  await rm(dir, { recursive: true, force: true });
}
