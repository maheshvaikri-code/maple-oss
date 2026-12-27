// Run after npm run extension. MAPLE_DESIGN_WEB_DIR retains local screenshots.
import { captureViews } from "./design-capture.mjs";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { generateKeyPairSync } from "node:crypto";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { schema } from "../lab-services.mjs";
import { start } from "../serve.mjs";

const shots = process.env.MAPLE_DESIGN_WEB_DIR;
const issues = [];
const temp = await mkdtemp(join(tmpdir(), "maple-design-"));
const server = await start(0);
const local = "http://127.0.0.1:" + server.address().port;
const desk = "https://desk.localhost";
const profile = {
  origin: desk, schema, qwen: false, nonce: "0".repeat(64),
  peerOrigin: "https://partner.localhost:4001",
  mcpOrigin: "https://tools.localhost:4002",
  publicKey: generateKeyPairSync("ed25519").publicKey
    .export({ format: "der", type: "spki" }).toString("base64"),
};

async function inspect(page, name) {
  await page.keyboard.press("Tab");
  if (!(await page.locator(":focus-visible").count())) issues.push(name + " missing focus");
  await page.evaluate(() => scrollTo(0, 0));
  const colors = new Set();
  for (const colorScheme of ["light", "dark"]) {
    await page.emulateMedia({ colorScheme });
    for (const [width, zoom] of [[1280, 1], [1440, 1], [375, 1], [1280, 2]]) {
      await page.setViewportSize({ width, height: 900 });
      await page.evaluate((scale) => { document.documentElement.style.zoom = scale; }, zoom);
      const label = [name, colorScheme, width, zoom].join("-");
      const state = await page.evaluate(() => ({
        color: getComputedStyle(document.body).color,
        overflow: document.documentElement.scrollWidth - innerWidth,
        motion: document.getAnimations().length,
        clipped: [...document.querySelectorAll("main, section, article, table, form, fieldset, [data-bot=panel]")]
          .filter((el) => el.clientWidth && el.scrollWidth > el.clientWidth + 1)
          .map((el) => el.id || el.tagName),
        zoom: Number(getComputedStyle(document.documentElement).zoom),
      }));
      colors.add(state.color);
      if (state.overflow > 1) issues.push(label + " overflow " + state.overflow);
      if (state.clipped.length) issues.push(label + " clipped " + state.clipped);
      if (state.motion) issues.push(label + " unexpected motion");
      assert.equal(state.zoom, zoom);
      if (shots) await captureViews(page, shots, label);
    }
  }
  assert.equal(colors.size, 2, name + " theme change");
  await page.evaluate(() => { document.documentElement.style.zoom = 1; });
  console.log(name, "light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion");
}

let browser;
try {
  const project = join(temp, "starter");
  const site = join(temp, "site");
  execFileSync(process.execPath, ["deploy.mjs", "init", project]);
  execFileSync(process.execPath, ["deploy.mjs", "build", project, site]);
  // GPU compositing can repeat the first tile in tall screenshots on macOS.
  browser = await chromium.launch({ channel: "chrome", args: ["--disable-gpu"] });
  const page = await browser.newPage({ reducedMotion: "reduce", serviceWorkers: "block" });
  page.setDefaultTimeout(5000);
  page.on("pageerror", (e) => issues.push(e.message));
  let score;
  await page.route("**/*", (route) => {
    const { origin, pathname } = new URL(route.request().url());
    if (origin === desk && /^\/[\w.-]+$/.test(pathname)) {
      if (pathname === "/profile.json") return route.fulfill({ json: profile });
      return route.fulfill({ path: join(site, pathname) });
    }
    if (origin === local) {
      if (pathname === "/api/score") return score(route);
      if (/^\/enterprise\.(css|html|js)$/.test(pathname))
        return route.fulfill({ path: join("public", pathname) });
      if (pathname.startsWith("/popup/"))
        return route.fulfill({ path: join("dist/extension", pathname.slice(7)) });
      return route.continue();
    }
    issues.push("Unexpected request to " + origin);
    return route.abort();
  });
  const enter = (selector) => page.locator(selector).press("Enter");
  const visible = (selector) => page.locator(selector).waitFor();
  await page.goto(local);
  await page.locator("#winner").filter({ hasText: "Northstar Supply" }).waitFor();
  const offers = await page.locator("#maple-offers").textContent();
  await enter("#observe-toggle");
  await visible("#observe-export");
  await inspect(page, "supplier-observe");
  await enter('[data-bot="toggle"]');
  await page.locator('[data-bot="question"]').fill("Budget");
  await enter('[data-bot="ask"]');
  await visible('[data-bot="answer"]');
  await page.locator('[data-bot="question"]').focus();
  await inspect(page, "widget");
  await page.keyboard.press("Escape");
  await visible('[data-bot="toggle"]:focus');

  await page.fill("#budget", "3800");
  await page.getByText("Ready to compare").waitFor();
  assert.equal(await page.locator("#export").isDisabled(), true);
  await enter("#run");
  await page.locator("#winner").filter({ hasText: "No match" }).waitFor();

  await page.goto(local + "/desk");
  await page.fill("#values", "-3,4,7");
  await enter("#calculate");
  await page.locator("#local").filter({ hasText: "8" }).waitFor();
  await inspect(page, "platform");

  await page.goto(local + "/enterprise.html");
  const open = async () => {
    await page.fill("#token", "a".repeat(64));
    await enter("#open");
  };
  const pending = Promise.withResolvers();
  score = (route) => pending.promise.then(() => route.fulfill({ status: 503 }));
  await open();
  await page.getByText("Loading scorecards…").waitFor();
  pending.resolve();
  await visible("#status[data-error]");
  await visible("#token:focus");
  const report = {
    tenant: "north", end_ms: Date.now(), window_ms: 86400000, expires_in_ms: 120000,
    groups: [], recent: [],
  };
  score = (route) => route.fulfill({ json: report });
  await open();
  await page.getByText("No recent events.").waitFor();
  report.groups.push({
    name: "supplier", kind: "workflow", alerts: [],
    current: { count: 1, errors: 0, timed: 1, scored: 0, p95_ms: 20 },
    previous: { count: 0, errors: 0, timed: 0, scored: 0 },
  });
  report.recent.push({
    timestamp_ms: report.end_ms - 1000, producer: "desk", kind: "workflow",
    status: "ok", trace_id: crypto.randomUUID(),
  });
  await enter("#refresh");
  await visible(".events");
  await inspect(page, "enterprise");
  score = (route) => route.fulfill({ status: 401 });
  await enter("#refresh");
  await page.getByText(/Access denied/).waitFor();
  assert.equal(await page.locator("#report").innerText(), "");
  await visible("#token:focus");

  await page.goto(desk + "/index.html");
  await visible("#run:enabled");
  await enter("#run");
  await visible('[data-state="success"]');
  await inspect(page, "network");
  await page.goto(desk + "/live.html");
  await page.locator("select").selectOption({ label: "Billing" });
  await page.getByRole("button", { name: "Review request" }).press("Enter");
  await visible("#allow");
  await inspect(page, "live");
  await enter("#deny");
  await visible('[data-state="denied"]');

  // Exercise the packaged view without installing an extension or granting tab access.
  await page.addInitScript((result) => {
    chrome.tabs = { query: async () => [{ id: 1, url: "http://127.0.0.1:4173/" }] };
    chrome.scripting = { executeScript: async () => [{ result }] };
  }, offers);
  await page.goto(local + "/popup/popup.html");
  await enter("#read");
  await visible("ol li:first-child");
  await inspect(page, "popup");
  assert.deepEqual(issues, []);
} finally {
  await browser?.close();
  server.close();
  await rm(temp, { recursive: true, force: true });
}
