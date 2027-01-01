import { studioPage } from "./studio-page.mjs";
// Requires local PostgreSQL 17 binaries, MAPLE durable extra and Chrome.
import { walkCapabilities } from "./studio-capabilities.mjs";
import { fitWindow } from "./design-capture.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { readFile, mkdir } from "node:fs/promises";
import { chromium } from "playwright";
const root = new URL("../../../", import.meta.url);
const shots = process.env.MAPLE_STUDIO_SHOTS;
if (shots) await mkdir(shots, { recursive: true });
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-gpu", "--disable-partial-raster"],
});
const lab = spawn(process.env.PYTHON || "python", ["-m", "tests.studio_lab"], {
  cwd: root,
  stdio: ["pipe", "pipe", "inherit"],
});
const finished = once(lab, "exit");
const errors = [];
const button = (p, name) => p.getByRole("button", { name, exact: true });
async function capture(p, name) {
  await p.evaluate(() => document.fonts.ready);
  const size = await p.evaluate(() => [
    document.documentElement.scrollWidth,
    document.documentElement.clientWidth,
  ]);
  assert.ok(size[0] <= size[1] + 1, name + " overflow " + size);
  if (shots) await fitWindow(p);
  if (shots)
    await p.screenshot({
      path: shots + "/" + name + ".png",
      animations: "disabled",
      fullPage: false,
    });
}
async function checkLogo(page) {
  const logo = page.getByRole("img", { name: "MAPLE", exact: true });
  await logo.waitFor();
  const box = await logo.evaluate((svg) => {
    const { width, height } = svg.querySelector("use").getBoundingClientRect();
    return { width, height, viewport: svg.getBoundingClientRect().toJSON() };
  });
  assert.ok(box.width >= 90 && box.height >= 24, JSON.stringify(box));
  assert.ok(Math.abs(box.viewport.width / box.viewport.height - 764 / 210) < 0.05);
}
try {
  const lines = createInterface({ input: lab.stdout });
  const first = await Promise.race([
    once(lines, "line"),
    finished.then(() => {
      throw Error("lab failed");
    }),
  ]);
  const endpoints = JSON.parse(first[0]);
  async function open(role) {
    const [url, token] = endpoints[role];
    const page = await browser.newPage({
      viewport: { width: 1440, height: 1220 },
      reducedMotion: "reduce",
    });
    page.setDefaultTimeout(5500);
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.text().includes("Content Security Policy")) errors.push(m.text());
    });
    page.on("request", (r) => {
      if (!r.url().startsWith(url + "/") && !r.url().startsWith("blob:"))
        errors.push("external request");
    });
    if (role === "author") await page.clock.install();
    let reads = 0;
    page.on("request", (r) => {
      if (r.url().endsWith("/api/snapshot")) reads++;
    });
    await page.goto(url);
    await checkLogo(page);
    if (role === "author") {
      await page.clock.fastForward(31000);
      assert.equal(reads, 0, "login must remain idle until authenticated");
    }
    if (role === "reviewer") {
      await page.emulateMedia({ colorScheme: "light" });
      await page.waitForFunction(() => document.documentElement.dataset.theme === "light");
      await button(page, "Switch theme").click();
      assert.equal(await button(page, "Switch theme").getAttribute("aria-pressed"), "true");
    }
    await page.getByLabel("Session key").fill(token);
    await page.keyboard.press("Enter");
    await page
      .getByRole("heading", { name: "Overview", exact: true })
      .waitFor();
    assert.ok(!page.url().includes(token));
    assert.ok(
      !(await page.evaluate(() => localStorage.length + sessionStorage.length)),
    );
    return page;
  }
  const p = await open("author");
  await p.getByText("Atlas", { exact: true }).first().waitFor();
  for (const width of [1440, 1280, 390]) {
    await p.setViewportSize({ width, height: width > 800 ? 1220 : 844 });
    for (const theme of ["light", "dark"]) {
      await p.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
      await p.waitForFunction(
        (expected) => document.documentElement.dataset.theme === expected,
        theme,
      );
      await checkLogo(p);
      const roleHeight = await p.locator("#role").evaluate(
        (el) => el.offsetHeight / parseFloat(getComputedStyle(el).lineHeight),
      );
      assert.ok(roleHeight <= 1.1, "Author must fit on one line");
      await capture(p, theme + "-" + width);
      assert.equal(
        await p.evaluate(() => document.documentElement.dataset.theme),
        theme,
      );
      assert.equal(await p.evaluate(() => document.getAnimations().length), 0);
      if (width === 1440) {
        const ratios = await p.evaluate(() => {
          const style = getComputedStyle(document.documentElement);
          function lum(name) {
            const hex = style
              .getPropertyValue("--" + name)
              .trim()
              .slice(1);
            const rgb =
              hex.length === 3 ? [...hex].map((c) => c + c) : hex.match(/../g);
            return rgb.reduce((sum, component, i) => {
              const v = parseInt(component, 16) / 255;
              return (
                sum +
                [0.2126, 0.7152, 0.0722][i] *
                  (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
              );
            }, 0);
          }
          return [
            "ink paper",
            "sub bg",
            "accent tint",
            "ok ok-bg",
            "warn warm",
            "danger red",
            "blue sky",
          ].map((pair) => {
            const [a, b] = pair.split(" ").map(lum);
            return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
          });
        });
        assert.ok(
          ratios.every((v) => v >= 4.5),
          theme + " contrast " + ratios,
        );
        assert.equal(await p.getByRole("button", { name: /^$/ }).count(), 0);
        assert.equal(
          await p.getByRole("navigation", { name: "Studio" }).count(),
          1,
        );
        assert.equal(
          await p
            .locator("button:visible")
            .evaluateAll((els) =>
              els.every((e) => e.offsetHeight >= 44 && e.offsetWidth >= 44),
            ),
          true,
          "touch targets",
        );
        const group = p.locator(".metrics");
        const before = await group.screenshot();
        await (await studioPage(p, "Agents")).click();
        await (await studioPage(p, "Overview")).click();
        assert.ok(
          before.equals(await group.screenshot()),
          "metric pixels changed after round trip",
        );
      }
    }
  }
  await p.setViewportSize({ width: 1280, height: 960 });
  await p.evaluate(() => (document.documentElement.style.zoom = "200%"));
  await capture(p, "double");
  assert.equal(
    await p
      .locator(".split")
      .evaluate(
        (e) => getComputedStyle(e).gridTemplateColumns.split(" ").length,
      ),
    1,
  );
  await p.evaluate(() => (document.documentElement.style.zoom = ""));
  await p.emulateMedia({
    colorScheme: "light",
    reducedMotion: "no-preference",
  });
  await p.waitForFunction(() => document.documentElement.dataset.theme === "light");
  await walkCapabilities(p, capture);
  await (await studioPage(p, "Agents")).focus();
  await p.keyboard.press("Enter");
  await p.getByRole("heading", { name: "Agents", exact: true }).waitFor();
  await capture(p, "agents");
  await (await studioPage(p, "Workflow Runs")).click();
  await capture(p, "runs");
  await button(p, "View run").last().click();
  await p.getByText("Stage 3").waitFor();
  await p.keyboard.press("Escape");
  await (await studioPage(p, "Audit Logs")).click();
  const file = p.waitForEvent("download");
  await button(p, "Export JSON").click();
  const contents = await readFile(await (await file).path(), "utf8");
  assert.ok(
    !/test-only-secret|rowan|mira|console|grants|subject/.test(contents),
  );
  assert.equal(JSON.parse(contents).nodes.east.allowed, 16);
  await (await studioPage(p, "Access Policies")).click();
  await capture(p, "policy");
  await button(p, "Add grant").focus();
  await p.keyboard.press("Enter");
  await p.getByRole("dialog", { name: "Add grant" }).waitFor();
  await p.keyboard.press("Tab");
  assert.ok(
    await p.evaluate(() => document.activeElement.closest("dialog") !== null),
  );
  await p.keyboard.press("Escape");
  assert.ok(
    await button(p, "Add grant").evaluate((e) => document.activeElement === e),
  );
  await button(p, "Add rule").click();
  await p.getByLabel("Role", { exact: true }).fill("reader");
  await p.getByLabel("Path, e.g. /healthz").fill("/v1/jobs");
  await p.getByLabel("Scope, e.g. health:read").fill("jobs:read");
  await p.getByLabel("Purpose").fill("ops");
  await button(p, "Save to draft").click();
  await p.getByText("/v1/jobs", { exact: true }).waitFor();
  await button(p, "Offboard mira").press("Enter");
  assert.equal(await p.evaluate(() => document.activeElement.id), "main");
  await p.keyboard.press("Enter");
  await button(p, "Offboard devon").waitFor();
  await button(p, "Offboard rowan").waitFor();
  await button(p, "Review draft").click();
  await capture(p, "diff");
  await p.route(
    "**/api/propose",
    (route) => route.fulfill({ status: 409, json: {} }),
    { times: 1 },
  );
  await button(p, "Submit proposal").click();
  await p.getByText(/Policy changed or proposal expired/).waitFor();
  await p.getByRole("dialog").getByText(/mira/).waitFor();
  await button(p, "Submit proposal").click();
  await p.getByText("Proposal submitted", { exact: true }).waitFor();
  const r = await open("reviewer");
  await (await studioPage(r, "Capabilities")).click();
  await r.getByText("Approve or reject pending policy changes.").waitFor();
  await button(r, "Open Review inbox").click();
  await button(r, "Inspect").first().click();
  await capture(r, "review");
  await button(r, "Approve").click();
  await button(r, "Confirm approval").click();
  await r.getByText("Proposal approved", { exact: true }).waitFor();
  await button(r, "Inspect").last().click();
  await r.getByText(/The policy changed/).waitFor();
  assert.equal(await button(r, "Approve").count(), 0);
  await button(r, "Reject").click();
  await button(r, "Confirm rejection").click();
  await r.getByText("Proposal rejected", { exact: true }).waitFor();
  await (await studioPage(r, "Access Policies")).click();
  await r.getByText("/v1/jobs", { exact: true }).waitFor();
  assert.equal(await r.getByText("mira", { exact: true }).count(), 0);
  await (await studioPage(p, "Overview")).click();
  await p.route("**/api/snapshot", (route) =>
    route.fulfill({ status: 503, json: { error: "unavailable" } }),
  );
  await button(p, "Refresh").click();
  await button(p, "Retry").waitFor();
  await capture(p, "unavailable");
  await p.unroute("**/api/snapshot");
  await button(p, "Retry").click();
  await button(p, "Retry").waitFor({ state: "hidden" });
  let release;
  const gate = new Promise((resolve) => {
    release = resolve;
  });
  await p.route("**/api/snapshot", async (route) => {
    await gate;
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: { ...(await response.json()), agents: [], runs: [], nodes: {} },
    });
  });
  await button(p, "Refresh").click();
  await p.getByText("Refreshing project…", { exact: true }).waitFor();
  release();
  await p
    .getByText("No registered agents.")
    .or(p.getByText("No agents registered for this project.", { exact: true }))
    .waitFor();
  await p.getByText("No retained decisions.").waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  const [code] = await finished;
  assert.equal(code, 0);
}
