import { fitWindow } from "./design-capture.mjs";
import { studioPage } from "./studio-page.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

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
    await p.clock.install();
    await p.goto(url);
    await p.getByLabel("Session key").fill(key);
    await p.keyboard.press("Enter");
    await p.getByRole("heading", { name: "Overview", exact: true }).waitFor();
    return p;
  }
  const p = await login("author");
  const open = async (page) => (await studioPage(page, "Agents")).click();
  const button = (name) => p.getByRole("button", { name, exact: true });
  const click = (name) => button(name).click();
  const labPage = p.locator("#agent-build");
  const see = (text) =>
    labPage.getByText(text, { exact: true }).first().waitFor();
  await p.route("**/api/ecosystem", (route) => route.fulfill({ status: 503 }), {
    times: 1,
  });
  await open(p);
  await click("Reload draft");
  await see("Scout");
  const registry = await p.locator("#results").innerText();
  const shots = process.env.MAPLE_AGENT_SHOTS;
  async function capture(stage) {
    for (const theme of ["light", "dark"]) {
      await p.emulateMedia({ colorScheme: theme });
      for (const [width, zoom] of [
        [1280, 1],
        [1440, 1],
        [390, 1],
        [1280, 2],
      ]) {
        await p.setViewportSize({ width, height: 940 });
        await p.evaluate((z) => {
          document.body.style.zoom = String(z);
          scrollTo(0, 0);
        }, zoom);
        assert.ok(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1,
          ),
        );
        if (shots) await fitWindow(p);
        if (shots)
          await p.screenshot({
            path:
              shots +
              "/" +
              stage +
              "-" +
              theme +
              "-" +
              width +
              "-" +
              zoom +
              ".png",
          });
      }
    }
    await p.evaluate(() => {
      document.body.style.zoom = "";
    });
  }
  await capture("start");
  await button("Edit draft").press("Enter");
  await p.getByLabel("Agent name").fill("Atlas-Lab");
  const first = await p.locator("#results .gridrow b").first().textContent();
  await p.route(
    "**/api/snapshot",
    async (route) => {
      const response = await route.fetch();
      const json = await response.json();
      json.agents.reverse();
      await route.fulfill({ response, json });
    },
    { times: 1 },
  );
  await p.clock.fastForward(31000);
  await p.waitForFunction(
    (id) => document.querySelector("#results .gridrow b")?.textContent !== id,
    first,
  );
  assert.equal(await p.evaluate(() => document.activeElement.name), "name");
  // Restore the server order before comparing the registry across lab operations.
  await p.clock.fastForward(31000);
  await p.waitForFunction(
    (id) => document.querySelector("#results .gridrow b")?.textContent === id,
    first,
  );
  await p.route("**/api/snapshot", (route) => route.fulfill({ status: 503 }), {
    times: 1,
  });
  await p.clock.fastForward(31000);
  await click("Retry");
  await labPage.getByText(/Save or cancel/).waitFor();
  assert.equal(await p.getByLabel("Agent name").inputValue(), "Atlas-Lab");
  await p.locator("#refresh").click();
  await labPage.getByText(/Save or cancel/).waitFor();
  assert.equal(await p.getByLabel("Agent name").inputValue(), "Atlas-Lab");
  await p.clock.fastForward(31000);
  await button("Retry").waitFor({ state: "hidden" });
  assert.equal(await p.getByLabel("Agent name").inputValue(), "Atlas-Lab");
  await p.getByLabel("Knowledge lookup").selectOption("disabled");
  await click("Save draft");
  await click("Run test");
  await click("Evaluate run");
  await see("Evaluation failed");
  assert.equal(await button("Review staging").count(), 0);
  await click("Edit draft");
  await p.getByLabel("Knowledge lookup").selectOption("enabled");
  await click("Save draft");
  await click("Run test");
  await p.getByLabel("Next test topic").fill("other");
  await click("Evaluate run");
  await click("Review staging");
  await labPage.getByText(/Evaluated run .* · access/).waitFor();
  await capture("review");
  await click("Cancel");
  await click("Review staging");
  await click("Confirm staging");
  await click("Test staged agent");
  await see("Smoke test passed");
  await capture("staged");
  await see("Matches staging");
  await click("Edit draft");
  await p.getByLabel("Agent name").fill("Atlas-Replacement");
  await click("Save draft");
  await see("Differs from staging");
  await p.getByLabel("Test topic").fill("access");
  await click("Run test");
  await click("Evaluate run");
  await click("Review staging");
  await click("Confirm staging");
  await labPage
    .locator("strong")
    .filter({ hasText: /Atlas-Replacement/ })
    .waitFor();
  await click("Revert staging");
  await labPage.getByText(/After confirmation · Atlas-Lab/).waitFor();
  await click("Confirm revert");
  await labPage
    .locator("strong")
    .filter({ hasText: /Atlas-Lab/ })
    .waitFor();
  await see("Differs from staging");
  await click("Revert staging");
  await click("Confirm revert");
  await see("Empty slot");
  assert.equal(await p.locator("#results").innerText(), registry);
  await click("Edit draft");
  await p.getByLabel("Agent name").fill("Stale");
  const second = await login("author");
  await open(second);
  await second.getByRole("button", { name: "Run test", exact: true }).click();
  await second
    .getByRole("button", { name: "Evaluate run", exact: true })
    .waitFor();
  await click("Save draft");
  await labPage.getByText(/changed elsewhere/).waitFor();
  assert.equal(await p.getByLabel("Agent name").inputValue(), "Stale");
  await click("Reload draft");
  await see("Atlas-Replacement");
  await p.route(
    "**/api/ecosystem",
    async (route) => {
      await route.fetch();
      await route.abort();
    },
    { times: 1 },
  );
  await click("Evaluate run");
  await labPage.getByText(/unconfirmed/).waitFor();
  assert.equal(await button("Review staging").count(), 0);
  await click("Reload draft");
  await button("Review staging").waitFor();
  const reviewer = await login("reviewer");
  await open(reviewer);
  await reviewer.getByText(/Registration access only/).waitFor();
  assert.equal(await reviewer.locator("#agent-build button").count(), 0);
  await reviewer.getByRole("button", { name: "Inspect agent" }).first().click();
  await reviewer.getByRole("dialog").waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Agents passed · draft, failed and passing evaluation, stage, verify, revert, conflict, lost reply, reviewer, registry and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
