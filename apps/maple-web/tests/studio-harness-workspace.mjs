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
  const reviewer = await login("reviewer");
  const area = (page) => page.locator("#harness-workspace");
  const panel = area(p);
  const control = (id, page = p) => area(page).locator("#h-" + id);
  const status = async (name, page = p) =>
    control("status", page)
      .filter({ hasText: new RegExp(name, "i") })
      .waitFor({ timeout: 25000 });
  const command = async (id, op = id, page = p) => {
    const ready = area(page).locator("#h-" + id + ":enabled");
    await ready.waitFor();
    const call = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/agent-harness") &&
        r.request().postDataJSON().op === op,
    );
    await ready.press("Enter");
    const reply = await call;
    assert.equal(reply.status(), 200, op);
    return reply.json();
  };
  p.on("dialog", (d) => d.accept());
  reviewer.on("dialog", (d) => d.accept());
  await control("save").waitFor();
  await inspect(p, "empty", panel);
  const first = await command("save");
  assert.equal(first.definitions.length, 1);
  await control("goal").fill(
    "Compare Atlas, Beacon and Cedar and recommend a supplier.",
  );
  const created = await command("submit");
  await status("queued");
  const uid = created.selected;
  assert.ok(uid);
  const planned = await command("step");
  await status("queued");
  assert.ok(planned.runs[0].work.plan.length);
  await command("pause");
  await status("paused");
  await (await studioPage(p, "Agents")).click();
  await p.locator("#agent-fleet").waitFor();
  await (await studioPage(p, "Agent Harness")).click();
  await status("paused");
  await command("resume");
  await status("queued");
  await command("run", "step");
  await status("review");
  assert.doesNotMatch(await panel.innerText(), /\[atlas.txt\]/i);
  await status("review", reviewer);
  await control("files", reviewer)
    .getByText("recommendation.md", { exact: true })
    .waitFor();
  assert.ok(!(await control("approve").isVisible()));
  assert.match(
    await control("files", reviewer).innerText(),
    /Recommendation — Beacon/,
  );
  await inspect(reviewer, "review", area(reviewer));
  const approved = await command("approve", "decide", reviewer);
  assert.equal(approved.runs[0].status, "completed");
  await status("completed");
  assert.match(await control("files").innerText(), /Recommendation — Beacon/);
  await inspect(p, "released", panel);
  await control("goal").fill("Find the fastest supplier. Exclude Atlas.");
  const branch = await command("branch");
  assert.equal(branch.runs[0].parent, uid);
  await status("queued");
  await command("run", "step");
  await status("review");
  await control("history", reviewer)
    .locator('option[value="' + branch.selected + '"]')
    .waitFor({ state: "attached" });
  await control("history", reviewer).selectOption(branch.selected);
  await status("review", reviewer);
  assert.match(
    await control("files", reviewer).innerText(),
    /Recommendation — Cedar/,
  );
  const denied = await command("deny", "decide", reviewer);
  assert.equal(denied.runs[0].status, "denied");
  await status("denied");
  assert.doesNotMatch(
    await control("files").innerText(),
    /Recommendation — Cedar/,
  );
  await control("goal").fill("Review a new order");
  await command("submit");
  await status("queued");
  await command("cancel");
  await status("cancelled");
  await control("config").locator("summary").click();
  await panel.getByLabel("Review archive lookup").check();
  await panel.getByLabel("Context (bytes)").fill("128");
  const newer = await command("save");
  assert.equal(newer.definitions.at(-1).version, 2);
  await control("goal").fill("Compare quotes with budget $900");
  const gated = await command("submit");
  await status("queued");
  await command("run", "step");
  await status("permission");
  await control("history", reviewer)
    .locator('option[value="' + gated.selected + '"]')
    .waitFor({ state: "attached" });
  await control("history", reviewer).selectOption(gated.selected);
  await status("permission", reviewer);
  assert.ok(!(await control("approve", reviewer).isVisible()));
  await command("allow", "authorize", reviewer);
  await status("queued");
  await command("run", "step");
  await status("review");
  assert.match(await control("events").innerText(), /Rebuilt citations/);
  assert.ok(!(await control("approve").isVisible()));
  await control("config").locator("summary").click();
  await panel.locator('[name="dataset"]').selectOption("custom");
  await control("price-Atlas").fill("600");
  const custom = await command("save");
  assert.deepEqual(custom.definitions.at(-1).quotes.Atlas, [600, 5]);
  for (const httpStatus of [409, 503]) {
    const draft = "Compare suppliers within 6 days " + httpStatus;
    await control("goal").fill(draft);
    let writes = 0;
    const pattern = "**/api/agent-harness";
    await p.route(pattern, (route) => {
      if (route.request().postDataJSON().op !== "submit")
        return route.continue();
      writes++;
      return route.fulfill({ status: httpStatus, json: {} });
    });
    await panel.locator("#h-submit:enabled").press("Enter");
    await control("error")
      .filter({ hasText: /Refresh runs/ })
      .waitFor();
    assert.equal(await control("submit").isDisabled(), true);
    assert.equal(
      await control("error").evaluate((e) => e === document.activeElement),
      true,
    );
    assert.equal(writes, 1);
    await p.unroute(pattern);
    await control("refresh").press("Enter");
    await panel.locator("#h-submit:enabled").waitFor();
    await control("error").waitFor({ state: "hidden" });
    assert.equal(await control("goal").inputValue(), draft);
    await command("submit");
    await status("queued");
    await command("cancel");
  }
  assert.deepEqual(failures, []);
  console.log(
    "Harness workspace passed · definition, checkpoint, resume, automatic steps, separate approval, artifacts, branching, denial, cancellation, tool permission, citation repair, custom quotes, conflict recovery, themes, reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
