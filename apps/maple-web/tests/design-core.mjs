// Run from any directory. MAPLE_CORE_SHOTS optionally retains synthetic captures.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { join } from "node:path";
import { chromium } from "playwright";

const root = new URL("../../../", import.meta.url);
const samples = JSON.parse(
  execFileSync(process.env.PYTHON || "python", ["-m", "tools.design_samples"], {
    cwd: root,
  }),
);
const origin = "http://127.0.0.1";
const shots = process.env.MAPLE_CORE_SHOTS;
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-gpu"],
});
try {
  const page = await browser.newPage({ reducedMotion: "reduce" });
  page.setDefaultTimeout(4000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (msg) => {
    if (/Content Security Policy/i.test(msg.text())) errors.push(msg.text());
  });
  let snapshot = () => ({ json: samples.snapshot });
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    const name = url.pathname.slice(1);
    if (url.origin === origin) {
      if (name === "snapshot") return route.fulfill(await snapshot());
      if (name === "api")
        return route.fulfill({ json: { role: "editor", versions: [] } });
      if (
        [
          "index.html",
          "style.css",
          "canvas.css",
          "app.js",
          "canvas.js",
        ].includes(name)
      ) {
        return route.fulfill({
          path: new URL("maple/designer/static/" + name, root).pathname,
        });
      }
      if (typeof samples[name] === "string") {
        return route.fulfill({ body: samples[name], contentType: "text/html" });
      }
    }
    errors.push(url.href);
    return route.abort();
  });
  const surfaces = {
    "index.html#token=sample": ".flow-node",
    observe: "summary",
    operations: "[role=region]",
    admin: "summary",
    console: "#rows button",
  };
  for (const [name, selector] of Object.entries(surfaces)) {
    await page.goto(origin + "/" + name);
    await page.locator(selector).first().waitFor();
    for (const colorScheme of ["light", "dark"]) {
      await page.emulateMedia({ colorScheme });
      for (const [width, zoom] of [
        [1280, 1],
        [1440, 1],
        [375, 1],
        [1280, 2],
      ]) {
        await page.setViewportSize({ width, height: 900 });
        await page.evaluate((z) => {
          document.documentElement.style.zoom = z;
        }, zoom);
        const label = [name.split(".")[0], colorScheme, width, zoom].join("-");
        if (shots)
          await page.screenshot({
            path: join(shots, label + ".png"),
            fullPage: true,
          });
        const state = await page.evaluate(() => ({
          overflow: document.documentElement.scrollWidth - innerWidth,
          dark:
            getComputedStyle(document.documentElement).colorScheme === "dark",
          motion: document.getAnimations().length,
        }));
        assert.ok(state.overflow <= 1, label + " overflow " + state.overflow);
        assert.equal(state.dark, colorScheme === "dark", label);
        assert.equal(state.motion, 0, label);
      }
    }
    await page.keyboard.press("Tab");
    assert.ok(await page.locator(":focus-visible").count(), name);
    if (name === "console") {
      await page.locator(selector).press("Enter");
      await page.keyboard.press("Escape");
      assert.ok(await page.locator("#rows button:focus").count());
      await page.locator("#search").fill("missing");
      await page.locator("#empty").waitFor();
      await page.locator("#reset").press("Enter");
      assert.ok(await page.locator("#search:focus").count());
      let release;
      snapshot = () =>
        new Promise((resolve) => {
          release = resolve;
        });
      await Promise.all([
        page.waitForRequest("**/snapshot"),
        page.locator("#refresh").press("Enter"),
      ]);
      await page.getByText("Loading operations…").waitFor();
      release({ status: 503 });
      await page.getByText(/Could not load operations/).waitFor();
      assert.ok(await page.locator("#snapshot").isHidden());
      snapshot = () => ({ json: samples.snapshot });
      await page.locator("#refresh").press("Enter");
      await page.locator(selector).waitFor();
    }
    console.log(
      name,
      "light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard",
    );
  }
  await page.goto(origin + "/empty");
  await page.getByText(/No events/).waitFor();
  await page.goto(origin + "/observe");
  await page.getByText("Unknown").first().waitFor();
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
