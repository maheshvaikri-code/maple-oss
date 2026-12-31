// The local host driver supplies disposable codes through stdin.
import assert from "node:assert/strict";
import { readFileSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const { origin, codes } = JSON.parse(readFileSync(0, "utf8"));
assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
const shots = process.env.MAPLE_AGENT_SHOTS;
if (shots) mkdirSync(shots, { recursive: true });
const browser = await chromium.launch({ channel: "chrome", args: ["--disable-gpu"] });
const errors = [];
const button = (page, name) => page.getByRole("button", { name, exact: true });
const status = (page, text) => page.getByRole("status").filter({ hasText: text }).waitFor();
const focused = async (control) => assert(await control.evaluate((el) => el === document.activeElement));

async function open() {
  const page = await browser.newPage({ reducedMotion: "reduce", colorScheme: "light" });
  page.setDefaultTimeout(5000);
  page.on("pageerror", (error) => errors.push(error.name));
  await page.route("**/*", (route) => {
    if (new URL(route.request().url()).origin === origin) return route.continue();
    errors.push("External request");
    return route.abort();
  });
  await page.goto(origin);
  return page;
}

async function login(page, code) {
  await page.getByLabel("One-time code").fill(code);
  await page.keyboard.press("Enter");
  await status(page, "Runs updated.");
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length));
  assert.equal(page.url(), origin + "/");
}

async function shot(page, name) {
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name);
  if (!shots) return;
  const size = page.viewportSize();
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  await page.setViewportSize({ width: size.width, height });
  await page.evaluate(
    () =>
      new Promise((resolve) => {
        window.scrollTo(0, 0);
        requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
      }),
  );
  await page.screenshot({ path: join(shots, name + ".png") });
  await page.setViewportSize(size);
}

async function matrix(page, prefix = "") {
  for (const scheme of ["light", "dark"]) {
    for (const width of [1280, 1440, 360]) {
      await page.setViewportSize({ width, height: 900 });
      await shot(page, prefix + scheme + "-" + width);
    }
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.evaluate(() => (document.documentElement.style.zoom = "200%"));
    await shot(page, prefix + scheme + "-zoom");
    await page.evaluate(() => (document.documentElement.style.zoom = ""));
    await button(page, scheme === "light" ? "Dark mode" : "Light mode").click();
  }
}

async function playground(page) {
  const goal = page.getByLabel("Preview goal");
  const pattern = page.getByLabel("Pattern", { exact: true });
  const preview = button(page, "Run preview");
  await goal.selectOption("Review access");
  await goal.focus();
  await page.keyboard.press("Tab");
  await focused(pattern);
  await pattern.selectOption("planner");
  await page.keyboard.press("Tab");
  await focused(preview);
  let release;
  const pause = new Promise((resolve) => (release = resolve));
  await page.route("**/api/preview", async (route) => {
    await pause;
    await route.fulfill({ status: 503 });
  }, { times: 1 });
  await page.keyboard.press("Enter");
  await status(page, "Running preview…");
  assert(await preview.isDisabled());
  await shot(page, "preview-loading");
  release();
  await status(page, /Preview failed/);
  await focused(preview);
  assert.equal(await goal.inputValue(), "Review access");
  assert.equal(await pattern.inputValue(), "planner");
  await shot(page, "preview-failed");
  await page.route("**/api/preview", (route) => route.fulfill({ json: { output: "partial" } }), { times: 1 });
  await page.keyboard.press("Enter");
  await status(page, /Preview failed/);
  assert(await page.locator("#preview-result").isHidden());
  const response = page.waitForResponse("**/api/preview");
  await page.keyboard.press("Enter");
  const reply = await response;
  assert.deepEqual(reply.request().postDataJSON(), { goal: "Review access", pattern: "planner" });
  assert(reply.ok());
  const result = await reply.json();
  await status(page, "Preview complete.");
  await focused(preview);
  const panel = page.locator("#preview-result");
  assert.equal(await panel.locator("pre").textContent(), result.output);
  assert.deepEqual(await panel.locator("li").allTextContents(), result.trace);
  assert.deepEqual(await panel.locator("dd").allTextContents(), [result.source, String(result.tokens), String(result.steps)]);
  const stages = page.locator("#plan button");
  assert.deepEqual(await stages.allTextContents(), result.trace);
  await page.keyboard.press("Tab");
  await focused(stages.first());
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  assert.equal(await stages.nth(1).getAttribute("aria-pressed"), "true");
  assert.match(await page.locator("#stage-detail").textContent(), /Completed .*Draft two/);
  await matrix(page, "preview-");
  await pattern.selectOption("critic");
  assert.match(await page.locator("#stage-detail").textContent(), /^Planned/);
  assert.equal(await stages.last().textContent(), "Revise");
  assert(await panel.isHidden());
  // A valid response for a different pattern must never replace this plan.
  await page.route("**/api/preview", (route) => route.fulfill({ json: result }), { times: 1 });
  await preview.click();
  await status(page, /Preview failed/);
  assert(await panel.isHidden());
  assert.match(await page.locator("#stage-detail").textContent(), /^Planned/);
  await preview.click();
  await status(page, "Preview complete.");
  await button(page, "Refresh").click();
  await status(page, "Runs updated.");
  assert.equal(await page.locator("#runs button").count(), 0);
}

try {
  const runner = await open();
  await shot(runner, "signin");
  await login(runner, codes.alice);
  await runner.getByText("No runs yet").waitFor();
  await shot(runner, "empty");
  const goal = runner.getByLabel("Goal", { exact: true });
  await focused(goal);
  await playground(runner);
  await goal.focus();
  await goal.selectOption({ label: "Review billing" });
  await runner.keyboard.press("Tab");
  await focused(button(runner, "Queue run"));

  // Drop the reply after committing. Only an identical request may be retried.
  const keys = [];
  await runner.route("**/api/submit", async (route) => {
    keys.push(route.request().postDataJSON().key);
    if (keys.length > 1) return route.continue();
    const response = await route.fetch();
    assert(response.ok());
    await route.abort();
  });
  await runner.keyboard.press("Enter");
  await status(runner, /unconfirmed/i);
  await focused(button(runner, "Retry request"));
  assert.equal(await goal.inputValue(), "Review billing");
  await shot(runner, "lost");
  await button(runner, "Refresh").click();
  await runner.getByText("Queued", { exact: true }).first().waitFor();
  assert(await button(runner, "Queue run").isDisabled());
  assert(await button(runner, "Run preview").isDisabled());
  await button(runner, "Retry request").focus();
  await runner.keyboard.press("Enter");
  await status(runner, "Run queued.");
  assert.equal(keys.length, 2);
  assert(keys[0] && keys[0] === keys[1]);

  let resume;
  const pause = new Promise((resolve) => (resume = resolve));
  await runner.route(
    "**/api/step",
    async (route) => {
      await pause;
      await route.fulfill({ status: 409 });
    },
    { times: 1 },
  );
  await button(runner, "Run research").click();
  await status(runner, "Running research…");
  assert(await button(runner, "Run research").isDisabled());
  resume();
  await status(runner, /stale/i);
  assert(await button(runner, "Run preview").isDisabled());
  assert(await button(runner, "Run research").isDisabled());
  await shot(runner, "stale");
  await runner.route("**/api/list", (route) => route.fulfill({ status: 503 }), { times: 1 });
  await button(runner, "Refresh").click();
  await status(runner, /refresh failed/i);
  await button(runner, "Refresh").click();
  await status(runner, "Runs updated.");
  assert.equal(await runner.locator("#runs button").count(), 1);
  for (const specialist of ["research", "review"]) {
    const action = button(runner, "Run " + specialist);
    await action.focus();
    await runner.keyboard.press("Enter");
    await runner
      .locator("#frames pre")
      .nth(specialist === "research" ? 0 : 1)
      .waitFor();
  }
  assert.equal(await button(runner, "Approve").count(), 0);
  assert.deepEqual(await runner.locator("#frames pre").allTextContents(), [
    "Output withheld until approval.",
    "Output withheld until approval.",
  ]);
  const reviewer = await open();
  await login(reviewer, codes.robin);
  assert.equal(await button(reviewer, "Run preview").count(), 0);
  assert.equal(await reviewer.getByRole("button", { name: "Queue run" }).count(), 0);
  await matrix(reviewer);
  const evidence = await reviewer.locator("#frames pre").allTextContents();
  assert.equal(evidence.length, 2);
  assert.match(evidence[0], /invoice/);
  assert(evidence.every((text) => text.trim()));
  await button(reviewer, "Deny").click();
  await reviewer.keyboard.press("Escape");
  await focused(button(reviewer, "Deny"));
  await button(reviewer, "Approve").click();
  await button(reviewer, "Confirm approval").click();
  await status(reviewer, "Run approved.");
  await button(runner, "Refresh").click();
  await button(runner, "Branch run").click();
  await status(runner, "Branch queued.");
  assert.equal(await runner.locator("#frames pre").count(), 0);
  await shot(runner, "branch");
  await runner.locator("#runs button").last().click();
  assert.deepEqual(await runner.locator("#frames pre").allTextContents(), evidence);
  await button(runner, "Sign out").click();
  await status(runner, "Signed out.");
  assert.equal(await runner.locator("#preview-result").textContent(), "");
  await focused(runner.getByLabel("One-time code"));
  assert.equal(await runner.locator("#frames pre").count(), 0);
  await reviewer.route("**/api/list", (route) => route.fulfill({ status: 401 }), { times: 1 });
  await button(reviewer, "Refresh").click();
  await status(reviewer, /session ended/i);
  assert.equal(await reviewer.locator("#frames pre").count(), 0);
  assert.deepEqual(errors, []);
  console.log(
    "Studio passed: sign-in, playground, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix",
  );
} finally {
  await browser.close();
}
