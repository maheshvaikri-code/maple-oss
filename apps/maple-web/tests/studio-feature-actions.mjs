import { captureViews } from "./design-capture.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
const shots = process.env.MAPLE_FEATURE_SHOTS;
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-gpu"],
});
const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--unified"],
  {
    cwd: new URL("../../../", import.meta.url),
    stdio: ["pipe", "pipe", "inherit"],
  },
);
const finished = once(lab, "exit");
const errors = [];
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    finished.then(() => {
      throw Error("Lab stopped");
    }),
  ]);
  const keys = JSON.parse(line);
  async function login(role) {
    const p = await browser.newPage({
      viewport: { width: 1440, height: 940 },
      colorScheme: "light",
      reducedMotion: "reduce",
    });
    p.setDefaultTimeout(8000);
    p.on("pageerror", (e) => errors.push(e.message));
    const [url, key] = keys[role];
    await p.goto(url);
    await p.getByLabel("Session key").fill(key);
    await p.keyboard.press("Enter");
    await p.getByRole("heading", { name: "Overview", exact: true }).waitFor();
    return p;
  }
  async function visit(role) {
    const p = await login(role);
    const search = p.locator(".studio-tree").getByLabel("Find a page");
    await search.fill("Feature Controls");
    await search.press("Enter");
    await p.getByRole("heading", { name: "Host attachments" }).waitFor();
    return p;
  }
  const p = await visit("author");
  const feature = (page, label) =>
    page
      .locator(".lab-features")
      .getByRole("button", { name: label, exact: true });
  const status = p.locator(".lab-features [role=status]");
  const commands = [];
  p.on("request", (r) => {
    if (r.url().endsWith("/api/ecosystem") && r.postDataJSON().op)
      commands.push(r.postDataJSON());
  });
  const change = async (page, label) => {
    page.once("dialog", (d) => d.accept());
    await feature(page, label).press("Enter");
  };
  const cancel = feature(p, "Disable scheduling");
  p.once("dialog", (d) => d.dismiss());
  await cancel.press("Enter");
  assert.equal(commands.length, 0);
  await p.getByLabel("Search records").fill("Cluster");
  const other = await visit("author");
  await feature(other, "Disable scheduling").waitFor();
  await change(p, "Disable scheduling");
  await feature(p, "Enable scheduling").waitFor();
  assert.deepEqual(commands, [
    {
      op: "feature",
      revision: 0,
      fields: { name: "scheduling", enabled: false },
    },
  ]);
  assert.equal(await p.getByLabel("Search records").inputValue(), "Cluster");
  await change(other, "Disable applications");
  await other.getByText(/Change refused/).waitFor();
  assert.equal(await other.locator(".lab-features button").count(), 0);
  await other.locator("#refresh").click();
  await feature(other, "Enable scheduling").waitFor();
  await feature(other, "Disable applications").waitFor();
  await p.route(
    "**/api/ecosystem",
    async (r) => {
      const response = await r.fetch();
      assert.equal(response.status(), 200);
      await r.abort();
    },
    { times: 1 },
  );
  await change(p, "Disable applications");
  await status.filter({ hasText: "may have been applied" }).waitFor();
  assert.equal(await p.locator(".lab-features button").count(), 0);
  await p.locator("#refresh").click();
  await feature(p, "Enable applications").waitFor();
  assert.equal(commands.length, 2);
  await change(p, "Disable staging");
  await feature(p, "Enable staging").waitFor();
  assert.ok(
    await feature(p, "Enable staging").evaluate(
      (e) => document.activeElement === e,
    ),
  );
  for (const theme of ["light", "dark"]) {
    if (theme === "dark") await p.locator("#theme").click();
    for (const width of [1440, 1280, 390, 640]) {
      await p.setViewportSize({ width, height: 940 });
      await p.evaluate(
        (zoom) => (document.body.style.zoom = zoom),
        width === 640 ? "200%" : "",
      );
      assert.ok(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
      );
      if (shots) await captureViews(p, shots, theme + width);
    }
    await p.evaluate(() => (document.body.style.zoom = ""));
  }
  for (const featureName of ["scheduling", "applications", "staging"]) {
    await change(p, "Enable " + featureName);
    await feature(p, "Disable " + featureName).waitFor();
  }
  assert.equal(commands.length, 6);
  const reviewer = await visit("reviewer");
  assert.equal(await reviewer.locator(".lab-features").count(), 0);
  await p.route(
    "**/api/ecosystem",
    async (r) => {
      const response = await r.fetch();
      await r.fulfill({
        response,
        json: { ...(await response.json()), workspace: "other" },
      });
    },
    { times: 1 },
  );
  await p.locator("#refresh").click();
  await status.filter({ hasText: "Could not read" }).waitFor();
  assert.equal(await p.locator(".lab-features button").count(), 0);
  assert.deepEqual(errors, []);
  console.log(
    "Studio feature controls passed · cancellation, three toggles, stale and lost responses, rediscovery, scope, roles and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
