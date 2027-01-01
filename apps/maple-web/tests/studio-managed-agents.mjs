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
    await p.goto(url);
    await p.getByLabel("Session key").fill(key);
    await p.keyboard.press("Enter");
    await p.getByRole("heading", { name: "Overview", exact: true }).waitFor();
    return p;
  }
  const p = await login("author");
  const open = async (page) => (await studioPage(page, "Agents")).click();
  const fleet = p.locator("#agent-fleet");
  const op = (name, el = fleet) =>
    el.locator('[data-fleet-action="' + name + '"]');
  const click = (name, el = fleet) =>
    el.getByRole("button", { name, exact: true }).click();
  const path = "**/api/agent-fleet";
  const shots = process.env.MAPLE_FLEET_SHOTS;
  async function verify(page, step) {
    for (const theme of ["light", "dark"]) {
      await page.emulateMedia({ colorScheme: theme });
      await page.waitForFunction(
        (t) => document.documentElement.dataset.theme === t,
        theme,
      );
      for (const [width, zoom] of [
        [1440, 1],
        [1280, 1],
        [390, 1],
        [1280, 2],
      ]) {
        await page.setViewportSize({ width, height: 940 });
        await page.evaluate((z) => {
          document.documentElement.style.zoom = String(z);
          scrollTo(0, 0);
        }, zoom);
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        );
        assert.ok(
          overflow <= 1,
          step + " " + width + " " + zoom + " overflow " + overflow,
        );
        if (shots) {
          await fitWindow(page);
          await page.screenshot({
            path:
              shots +
              "/" +
              step +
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
    }
    await page.evaluate(() => {
      document.documentElement.style.zoom = "";
    });
  }
  const endpoint = (response) => response.url().endsWith("/api/agent-fleet");
  async function run(page, btn, status = 200) {
    const result = page.waitForResponse(
      (response) =>
        endpoint(response) && Boolean(response.request().postDataJSON().op),
    );
    await btn.click();
    const reply = await result;
    assert.equal(reply.status(), status, btn.toString());
    if (status !== 200) return;
    const data = await reply.json();
    await page
      .locator("#agent-fleet[aria-busy=true]")
      .waitFor({ state: "detached" });
    assert.ok(data.available);
    return data;
  }
  await open(p);
  await fleet
    .getByRole("button", { name: "New agent", exact: true })
    .press("Enter");
  await fleet.locator("[name=name]").fill("Desk");
  let prompted = false;
  p.once("dialog", async (dialog) => {
    prompted = dialog.message().includes("Discard");
    await dialog.dismiss();
  });
  await open(p);
  assert.ok(prompted);
  assert.equal(await fleet.locator("[name=name]").inputValue(), "Desk");
  await verify(p, "configure");
  const created = await run(p, op("create"));
  assert.equal(created.agents.length, 1);
  const id = created.agents[0].id;
  const inspect = (data) => data.agents.find((a) => a.id === id);
  // Delay a successful response after the server has spent the work unit.
  let unlock;
  const gate = new Promise((resolve) => {
    unlock = resolve;
  });
  await p.route(
    path,
    async (route) => {
      const response = await route.fetch();
      await gate;
      await route.fulfill({ response });
    },
    { times: 1 },
  );
  const inFlight = run(p, op("test"));
  await fleet
    .locator("[role=status]")
    .filter({ hasText: /Applying agent change/ })
    .waitFor();
  try {
    await (await studioPage(p, "Overview")).click();
    await p.getByText(/Wait for the agent change/).waitFor();
    assert.equal(await p.locator("main h1").innerText(), "Agents");
  } finally {
    unlock();
  }
  const tested = await inFlight;
  assert.equal(inspect(tested).test.passed, true);
  await run(p, op("stage"));
  await fleet.getByLabel("Release replicas", { exact: true }).fill("2");
  const pending = await run(p, op("submit"));
  assert.equal(inspect(pending).review.state, "pending");
  assert.equal(await op("decide").count(), 0);
  const r = await login("reviewer");
  await open(r);
  const review = r.locator("#agent-fleet");
  const approve = review.locator("[data-fleet-action=decide][value=approve]");
  await approve.waitFor();
  assert.equal(await op("create", review).count(), 0);
  await verify(r, "decision");
  const approved = await run(r, approve);
  assert.equal(inspect(approved).review.state, "approved");
  assert.ok(!inspect(approved).test.output);
  await click("Refresh agents");
  const deployed = await run(p, op("promote"));
  assert.equal(inspect(deployed).release.version, 1);
  const release = fleet.locator("[data-environment=release]");
  const operate = (act) =>
    release.locator("[data-fleet-action=operate][value=" + act + "]");
  if (!inspect(deployed).release.running) await run(p, operate("start"));
  const invocation = await run(p, op("invoke", release));
  assert.equal(inspect(invocation).last.instance, 1);
  const invoked = await run(p, op("invoke", release));
  assert.equal(inspect(invoked).last.instance, 2);
  await operate("scale").locator("..").locator("[name=replicas]").fill("1");
  assert.equal(inspect(await run(p, operate("scale"))).release.replicas, 1);
  assert.ok(inspect(invoked).last.passed);
  assert.ok(inspect(invoked).metrics.tokens > 0);
  assert.deepEqual(await p.locator("[data-agent-usage]").allTextContents(), [
    "5",
    "5",
  ]);
  await fleet.getByText("100.0%", { exact: true }).waitFor();
  await verify(p, "running");
  const stopped = await run(p, operate("stop"));
  assert.equal(inspect(stopped).release.running, false);
  await run(p, operate("start"));
  await run(p, operate("restart"));
  await click("Edit definition");
  await fleet.locator("[name=model]").selectOption("detailed");
  const saved = await run(p, op("save"));
  assert.equal(inspect(saved).versions.length, 2);
  assert.equal(inspect(saved).release.version, 1);
  await click("Version history");
  await fleet.locator("[name=version]").selectOption("1");
  const restored = await run(p, op("restore"));
  assert.deepEqual(inspect(restored).versions[2], inspect(created).versions[0]);
  await click("Clone agent");
  await fleet.locator("[name=name]").fill("Desk-Copy");
  const clone = await run(p, op("clone"));
  assert.equal(clone.agents.length, 2);
  const copy = clone.agents.find((a) => a.id !== id);
  assert.equal(copy.release, null);
  await fleet.locator('[data-agent-id="' + copy.id + '"]').click();
  await run(p, op("archive"));
  await run(p, op("unarchive"));
  let delivered = 0;
  await p.route(
    path,
    async (route) => {
      const response = await route.fetch();
      assert.equal(response.status(), 200);
      delivered++;
      await route.abort();
    },
    { times: 1 },
  );
  await op("test").click();
  await fleet
    .locator("[role=status]")
    .filter({ hasText: /confirm|uncertain|unconfirmed/i })
    .waitFor();
  await click("Refresh agents");
  await op("stage").waitFor();
  assert.equal(delivered, 1);
  await p
    .getByRole("button", { name: "Inspect agent", exact: true })
    .first()
    .click();
  await p.getByRole("dialog").getByText("Task outcomes").waitFor();
  await p.keyboard.press("Escape");
  assert.deepEqual(errors, []);
  console.log(
    "Managed agents passed · create, test, stage, independent review, promotion, execution, stop/start/restart, immutable revision, restore, clone, archive, role boundaries and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
