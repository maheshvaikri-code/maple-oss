import { fitWindow } from "./design-capture.mjs";
import { studioPage } from "./studio-page.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--unified"],
  {
    cwd: new URL("../../../", import.meta.url),
    stdio: ["pipe", "pipe", "inherit"],
  },
);
const done = once(lab, "exit");
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-gpu"],
});
const failures = [];
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    done.then(() => {
      throw Error("Lab exited");
    }),
  ]);
  const credentials = JSON.parse(line);
  async function login(role) {
    const [url, key] = credentials[role];
    const page = await browser.newPage({
      reducedMotion: "reduce",
      colorScheme: "light",
    });
    page.setDefaultTimeout(7000);
    page.on("pageerror", (e) => failures.push(e.message));
    await page.goto(url);
    await page.getByLabel("Session key").fill(key);
    await page.keyboard.press("Enter");
    await (await studioPage(page, "Agent Harness")).click();
    return page;
  }
  const p = await login("author");
  const eco = p.locator("#ecosystem");
  const field = eco.getByLabel("Team goal");
  const exercise = eco.getByRole("button", { name: "Run agent team" });
  const evidence = eco.locator(".eco-evidence");
  await field.waitFor();
  assert.match(await evidence.innerText(), /Choose a goal/);
  async function inspect(page, label, anchor) {
    for (const theme of ["light", "dark"]) {
      await page.emulateMedia({ colorScheme: theme });
      await page.waitForFunction(
        (name) => document.documentElement.dataset.theme === name,
        theme,
      );
      for (const [width, zoom] of [
        [1440, 1],
        [1280, 1],
        [390, 1],
        [1280, 2],
      ]) {
        await page.setViewportSize({ width, height: 940 });
        await page.evaluate(
          (z) => (document.documentElement.style.zoom = String(z)),
          zoom,
        );
        await anchor.evaluate((el) => el.scrollIntoView({ block: "start" }));
        assert.ok(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1,
          ),
          label + " " + width,
        );
        if (process.env.MAPLE_HARNESS_SHOTS) {
          await fitWindow(page);
          await page.screenshot({
            path:
              process.env.MAPLE_HARNESS_SHOTS +
              "/" +
              [label, theme, width, zoom].join("-") +
              ".png",
          });
        }
      }
    }
    await page.evaluate(() => (document.documentElement.style.zoom = ""));
  }
  for (const goal of ["Review access", "Review delivery", "Review billing"]) {
    await field.selectOption(goal);
    const receipt = p.waitForResponse(
      (r) =>
        r.url().endsWith("/api/ecosystem") &&
        r.request().postDataJSON().op === "team",
    );
    await exercise.press("Enter");
    const reply = await receipt;
    assert.equal(reply.status(), 200);
    await eco
      .getByText("Exercise finished · " + goal, { exact: false })
      .waitFor();
    assert.equal(await field.inputValue(), goal);
    assert.match(
      await evidence.innerText(),
      /research → review[\s\S]+72[\s\S]+Output withheld/,
    );
    assert.equal((await reply.json()).exercises.receipts.team.approved, false);
  }
  await inspect(p, "exercise", eco);
  const log = eco.locator(".team-log li");
  assert.equal(await log.count(), 3);
  await eco
    .getByRole("button", { name: "Use goal from exercise 1" })
    .press("Enter");
  assert.equal(await field.inputValue(), "Review access");
  assert.equal(await log.count(), 3);
  let received = 0;
  await p.route(
    "**/api/ecosystem",
    async (route) => {
      const result = await route.fetch();
      assert.equal(result.status(), 200);
      received++;
      await route.abort();
    },
    { times: 1 },
  );
  await exercise.press("Enter");
  await eco.getByText(/Exercise state unconfirmed/).waitFor();
  assert.ok(await exercise.isDisabled());
  await p.route("**/api/ecosystem", (route) => route.fulfill({ status: 400 }), {
    times: 1,
  });
  const failedRefresh = p.waitForResponse(
    (r) => r.url().endsWith("/api/ecosystem") && r.status() === 400,
  );
  await p.locator("#refresh").click();
  await failedRefresh;
  await p.locator("#ecosystem:not([aria-busy]) .eco-task").waitFor();
  assert.ok(await exercise.isDisabled(), "failed refresh cannot unlock work");
  await p.locator("#refresh").click();
  await eco.getByText(/Draft retained/).waitFor();
  assert.equal(received, 1);
  assert.equal(await log.count(), 4);
  assert.match(await log.first().innerText(), /#4 · Review access/);
  for (let revision = 5; revision <= 9; revision++) {
    await exercise.press("Enter");
    await log
      .first()
      .filter({ hasText: "#" + revision + " · Review access" })
      .waitFor();
    assert.equal(await log.count(), Math.min(8, revision));
  }
  assert.match(await log.last().innerText(), /#2 · Review delivery/);
  await (await studioPage(p, "Quotas")).click();
  await eco.locator('[name="limit"]').fill("9");
  await eco.locator("form .primary").click();
  await eco
    .locator(".eco-bar")
    .getByText(/9 \/ 9/)
    .waitFor();
  await (await studioPage(p, "Agent Harness")).click();
  await field.waitFor();
  assert.ok(await exercise.isDisabled());
  assert.match(await eco.innerText(), /limit has been reached/);
  assert.equal(await log.count(), 1);
  const reviewer = await login("reviewer");
  await reviewer.locator("#ecosystem .eco-body h2").waitFor();
  assert.equal(await reviewer.locator("#ecosystem form").count(), 0);
  assert.deepEqual(failures, []);
  console.log(
    "Agent Harness passed · all three offline exercises, eight-receipt limit, goal reuse, lost reply, quota, withheld output, reviewer isolation, keyboard, themes, zoom and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
