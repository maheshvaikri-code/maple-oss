import { captureViews } from "./design-capture.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
const shots = process.env.MAPLE_CONTROLS_SHOTS;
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
  const p = await login("author");
  const tree = p.locator(".studio-tree");
  const search = tree.getByLabel("Find a page");
  async function visit(label) {
    await search.fill(label);
    await search.press("Enter");
    await p
      .getByRole("heading", { level: 1, name: label, exact: true })
      .waitFor();
    await p.locator(".eco-task").waitFor();
    assert.equal(await p.locator(".eco-open").count(), 0);
  }
  const op = p.locator("#eco-op"),
    submit = p.locator(".eco-task .primary"),
    evidence = p.locator(".eco-evidence");
  async function run(action, expected) {
    if ((await op.inputValue()) !== action) await op.selectOption(action);
    const response = p.waitForResponse((r) =>
      r.url().endsWith("/api/ecosystem"),
    );
    await submit.press("Enter");
    assert.equal((await response).status(), 200, action);
    await p.locator("#ecosystem:not([aria-busy]) .eco-task").waitFor();
    assert.match(await evidence.innerText(), expected, action);
  }

  const field = (name) => p.locator('.eco-fields [name="' + name + '"]');
  await visit("Worker Pools");
  await field("east").fill("3");
  await field("west").fill("1");
  await run("pool", /3 slots/);
  await visit("MAPLE Bot");
  await run("bot", /unused/i);
  await visit("MAPLE Workspace");
  await field("document").fill("The returns policy requires a blue envelope.");
  await run("workspace", /blue envelope/);
  await visit("MAPLE Web");
  await run("web", /Selection\s+Offer 1/);
  await field("budgetCents").fill("5000");
  await run("web", /No eligible offer/);
  assert.equal(await field("budgetCents").inputValue(), "5000");
  await visit("Web Network");
  await field("topic").selectOption("billing");
  await run("network", /billing.*review.*Released.*No/s);
  await visit("Schedules");
  await field("interval").fill("45");
  await field("jobs").fill("7");
  await field("paused").selectOption("Yes");
  await run("schedule", /Paused/);
  await op.selectOption("advance");
  assert.ok(await submit.isDisabled());
  await op.selectOption("schedule");
  await field("paused").selectOption("No");
  await run("schedule", /Minute 45/);
  await run("advance", /Minute 90.*Batch at minute 45.*7 \/ 7/s);
  await run("advance", /Minute 135.*Batch at minute 90/s);
  for (const theme of ["light", "dark"]) {
    if (theme === "dark") await p.locator("#theme").click();
    for (const width of [1440, 1280, 390, 640]) {
      await p.setViewportSize({ width, height: 940 });
      assert.ok(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
      );
      if (shots) await captureViews(p, shots, theme + width);
    }
    await p.setViewportSize({ width: 1280, height: 940 });
    await p.evaluate(() => (document.body.style.zoom = "200%"));
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
    );
    if (shots) await captureViews(p, shots, theme + "zoom");
    await p.evaluate(() => (document.body.style.zoom = ""));
  }
  await search.fill("Feature Controls");
  await search.press("Enter");
  p.once("dialog", (dialog) => dialog.accept());
  await p
    .getByRole("button", { name: "Disable scheduling", exact: true })
    .click();
  await p
    .getByRole("button", { name: "Enable scheduling", exact: true })
    .waitFor();
  await visit("Schedules");
  assert.ok(await submit.isDisabled());
  await p.getByRole("button", { name: "Open Feature Controls" }).click();
  await p
    .getByRole("button", { name: "Enable scheduling", exact: true })
    .waitFor();
  assert.deepEqual(errors, []);
  console.log("Studio lab control actions passed");
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
