// Private network simulation. Read one-use grants from the host over stdin.
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const { origin, codes } = JSON.parse(readFileSync(0, "utf8"));
const shots = process.env.MAPLE_MESH_SHOTS;
if (shots) mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
const errors = [];
const button = (page, name) => page.getByRole("button", { name, exact: true });
const text = (page, value) => page.getByText(value, {exact: true}).first().waitFor();
const ready = page => page.locator("main:not([aria-busy])").waitFor();
async function press(page, name) {
  await button(page, name).press("Enter");
  await ready(page);
  assert.equal(await page.locator("#status.error").count(), 0, await page.locator("#status").textContent());
}

async function signIn(page, code) {
  await page.getByLabel("One-time code").fill(code);
  await page.keyboard.press("Tab");
  assert.equal(await button(page,"Sign in").evaluate(el => el === document.activeElement), true);
  await page.keyboard.press("Enter");
  await ready(page);
  await text(page, "Refresh network");
  assert.equal(await page.locator("h1").evaluate(el => el === document.activeElement), true);
  const storage = await page.evaluate(() => JSON.stringify([localStorage, sessionStorage, location.href]));
  assert(!storage.includes(code));
}

async function login(actor) {
  const page = await browser.newPage({
    reducedMotion: "reduce", colorScheme: "light", viewport: { width: 1280, height: 900 },
  });
  page.setDefaultTimeout(10000);
  page.on("pageerror", e => errors.push(e.message));
  await page.route("**/*", route => {
    if (new URL(route.request().url()).origin === origin) return route.continue();
    errors.push("External request");
    return route.abort();
  });
  await page.goto(origin);
  await signIn(page, codes[actor]);
  return page;
}
async function capture(page, name, client) {
  await page.evaluate(async () => {
    scrollTo(0, 0);
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
  const [width, height, scale] = await page.evaluate(() =>
    [innerWidth, document.documentElement.scrollHeight, devicePixelRatio]);
  const { data } = await client.send("Page.captureScreenshot", {
    fromSurface: true, captureBeyondViewport: true,
    clip: { x: 0, y: 0, width, height, scale: 1 },
  });
  const png = Buffer.from(data, "base64");
  assert.equal(png.readUInt32BE(16), width * scale, name + " width");
  assert.equal(png.readUInt32BE(20), height * scale, name + " height");
  writeFileSync(join(shots, name + ".png"), png);
}

async function shot(page, name, width) {
  await page.setViewportSize({width, height: 900});
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), name);
  if (shots) {
    // Capture one viewport to avoid stitching while keyboard focus has scrolled the page.
    const height = await page.evaluate(() => document.documentElement.scrollHeight);
    // Chrome can switch to the physical window width during capture if
    // the override and screenshot are issued by different CDP sessions.
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width, height, deviceScaleFactor: 1, mobile: false,
    });
    await capture(page, name, cdp);
    await cdp.detach();
  }
}

try {
  const alice = await login("alice");
  await text(alice, "No handoffs yet.");
  assert.equal(await alice.locator("#operator").isVisible(), false);
  assert.equal(await alice.locator("#peer").isVisible(), false);
  assert(await alice.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches));
  await shot(alice, "empty", 1280);
  await alice.locator("#order").selectOption("serial");
  await text(alice, "Policy waits for routing. Handoff follows both checks.");
  await alice.context().setOffline(true);
  await press(alice, "Create local run");
  await press(alice, "Advance run");
  await text(alice, "policy · pending");
  await shot(alice, "serial", 375);
  await alice.context().setOffline(false);
  await alice.reload();
  await signIn(alice, codes.resume ?? codes.extra);
  await text(alice, "route · delivery");
  await alice.context().setOffline(true);
  await press(alice, "Advance run");
  await text(alice, "policy · allowed");
  await press(alice, "Advance run");
  await text(alice, "handoff · delivery");
  await button(alice, "Sync handoff").click();
  await alice.locator("#status.error").waitFor();
  await shot(alice, "offline", 375);
  await alice.context().setOffline(false);

  await button(alice, "Sync handoff").click();
  await text(alice, "Handoff not accepted. Check that a peer is registered for this topic, then retry sync.");
  await ready(alice);
  const pat = await login("pat");
  assert.equal(await pat.locator("#runner").isVisible(), false);
  await press(pat, "Register peer");
  const sam = await login("sam");
  const robin = await login("robin");
  await press(sam, "Use release 2");
  // Lose the first successful response, then resend the same saved run key.
  let submitted;
  await alice.route("**/api/submit", async route => {
    submitted = route.request().postDataJSON();
    const response = await route.fetch();
    if (!response.ok()) errors.push("Submit failed " + response.status());
    await route.abort();
  }, {times: 1});
  await button(alice, "Sync handoff").click();
  await alice.locator("#status.error").waitFor();
  await ready(alice);
  const retry = alice.waitForRequest("**/api/submit");
  await press(alice, "Sync handoff");
  assert.deepEqual((await retry).postDataJSON(), submitted);
  assert.equal(await alice.locator("article").count(), 1);
  await text(alice, "offered");

  await press(pat, "Refresh network");
  await press(pat, "Accept and authorize lookup");
  await press(sam, "Refresh network");
  await press(sam, "Pause ticks");
  assert.equal(await button(sam, "Run one tick").count(), 0);
  await press(sam, "Roll back to release 1");
  await press(sam, "Resume ticks");
  assert.match(await sam.locator("article").textContent(), /Release 2/);
  await press(sam, "Run one tick");
  await text(sam, "review");
  await press(alice, "Refresh network");
  await text(alice, "Output withheld until approval.");
  assert.equal(await alice.locator("article details").count(), 0);
  assert.equal(await button(alice, "Approve output").count(), 0);
  await press(robin, "Refresh network");
  assert(await robin.locator("details li").count() > 0);
  await shot(robin, "review", 375);
  await press(robin, "Approve output");
  await text(robin, "completed");
  await press(alice, "Refresh network");
  await alice.locator("summary").press("Enter");
  await alice.locator("details li").first().waitFor();
  await press(alice, "Branch job");
  assert.equal(await alice.locator("article").count(), 2);
  assert.match(await alice.locator("article").first().textContent(), /Release 1.*Branch of/);

  for (const width of [1280, 1440, 375]) {
    await shot(alice, "light-" + width, width);
    await button(alice, "Dark mode").click();
    await shot(alice, "dark-" + width, width);
    await button(alice, "Light mode").click();
  }
  // 200% browser zoom halves the CSS viewport at the same physical resolution.
  const cdp = await alice.context().newCDPSession(alice);
  await cdp.send("Emulation.setDeviceMetricsOverride", {
    width: 640, height: 450, deviceScaleFactor: 2, mobile: false,
  });
  assert.equal(await alice.evaluate(() => devicePixelRatio), 2);
  assert(await alice.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  assert.equal(await alice.evaluate(() => innerWidth), 640);
  if (shots) {
    const height = await alice.evaluate(() => document.documentElement.scrollHeight);
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: 640, height, deviceScaleFactor: 2, mobile: false,
    });
    await capture(alice, "zoom", cdp);
  }
  await cdp.detach();

  await alice.locator("#topic").selectOption("billing");
  await press(alice, "Create local run");
  await press(alice, "Advance run");
  await text(alice, "route · billing");
  await text(alice, "policy · allowed");
  await press(alice, "Advance run");
  await text(alice, "handoff · billing");
  await alice.route("**/api/snapshot", route => route.fulfill({status: 401, json: {}}), {times: 1});
  await button(alice, "Refresh network").click();
  await text(alice, "Sign in with a fresh one-time code.");
  assert.equal(await alice.locator("#workspace").isVisible(), false);
  assert.equal(await alice.locator("#runs option").count(), 0);
  assert.equal(await alice.locator("#jobs article").count(), 0);
  const download = sam.waitForEvent("download");
  await press(sam, "Export Observe events");
  const file = await (await download).path();
  assert(JSON.parse(readFileSync(file, "utf8")).events.length > 0);
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  await sam.route("**/api/snapshot", async route => {
    await pending;
    await route.fulfill({status: 409, json: {}});
  }, {times: 1});
  await button(sam, "Refresh network").click();
  await text(sam, "Working…");
  release();
  await text(sam, "Network state changed. Refresh before retrying.");
  await press(sam, "Refresh network");
  await press(sam, "Sign out");
  assert(await sam.locator("#code").evaluate(el => el === document.activeElement));
  assert.deepEqual(errors, []);
  console.log("Mesh Chrome passed · offline resume, lost reply, independent approval, rollback, replay, branch, export and layouts");
} finally {
  await browser.close();
}
