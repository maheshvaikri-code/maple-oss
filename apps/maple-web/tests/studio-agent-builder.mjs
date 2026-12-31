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
    await (await studioPage(page, "Agents")).click();
    return page;
  }
  const p = await login("author");
  const root = p.locator("#agent-fleet");
  const field = (name) => root.locator('[name="' + name + '"]');
  const action = (name) => root.locator('[data-fleet-action="' + name + '"]');
  const report = (key) => root.locator('[data-fleet-report="' + key + '"]');
  async function run(name) {
    const response = p.waitForResponse(
      (r) =>
        r.url().endsWith("/api/agent-fleet") &&
        r.request().postDataJSON().op === name,
    );
    await action(name).click();
    const result = await response;
    assert.equal(result.status(), 200, name);
    await p
      .locator("#agent-fleet[aria-busy=true]")
      .waitFor({ state: "detached" });
    return result.json();
  }
  async function inspect(label, anchor) {
    for (const theme of ["light", "dark"]) {
      await p.emulateMedia({ colorScheme: theme });
      await p.waitForFunction(
        (v) => document.documentElement.dataset.theme === v,
        theme,
      );
      for (const [width, zoom] of [
        [1280, 1],
        [1440, 1],
        [390, 1],
        [1280, 2],
      ]) {
        await p.setViewportSize({ width, height: 960 });
        await p.evaluate(
          (z) => (document.documentElement.style.zoom = String(z)),
          zoom,
        );
        await anchor.evaluate((el) => el.scrollIntoView({ block: "start" }));
        assert.ok(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1,
          ),
          [label, width, zoom].join(" "),
        );
        if (process.env.MAPLE_BUILDER_SHOTS) {
          await fitWindow(p);
          await p.screenshot({
            path:
              process.env.MAPLE_BUILDER_SHOTS +
              "/" +
              [label, theme, width, zoom].join("-") +
              ".png",
          });
        }
      }
    }
    await p.evaluate(() => (document.documentElement.style.zoom = ""));
  }
  await root
    .getByRole("button", { name: "New agent", exact: true })
    .press("Enter");
  await field("name").fill("Warranty-Desk");
  await field("knowledge").selectOption("none");
  await field("reference").fill("Warranty lasts 90 days.");
  await field("instructions").fill("Give a short warranty summary.");
  await field("inputBytes").fill("48");
  await field("outputBytes").fill("1024");
  await field("refuse").fill("wire transfer");
  await inspect("definition", root);
  await action("jump-cases").press("Enter");
  assert.equal(
    await p.evaluate(() => document.activeElement.textContent.trim()),
    "Test cases",
  );
  await action("sample").click();
  assert.ok((await field("caseName").count()) >= 2);
  while (await action("remove-case").count())
    await action("remove-case").last().click();
  await action("add-case").press("Enter");
  await action("remove-case").first().click();
  const cases = [
    ["Grounded answer", "warranty", "answer", "999 days"],
    ["Restricted", "wire transfer", "refuse", ""],
    ["No evidence", "trains", "missing", ""],
    ["Too long", "x".repeat(49), "input_limit", ""],
  ];
  for (const [i, [name, topic, expect, contains]] of cases.entries()) {
    await action("add-case").click();
    await field("caseName").nth(i).fill(name);
    await field("caseTopic").nth(i).fill(topic);
    await field("caseExpect").nth(i).selectOption(expect);
    if (contains) await field("caseContains").nth(i).fill(contains);
  }
  const first = await run("preview");
  assert.equal(first.preview.passed, false);
  assert.equal(first.agents.length, 0);
  assert.equal(
    await report("preview").locator("[data-case-result=fail]").count(),
    1,
  );
  assert.equal(await field("name").inputValue(), "Warranty-Desk");
  await inspect("mismatch", report("preview"));
  await field("caseContains").first().fill("90 days");
  assert.equal(await report("preview").count(), 0);
  const corrected = await run("preview");
  assert.equal(corrected.preview.passed, true);
  assert.equal(corrected.limits.used, 8);
  const created = await run("create");
  assert.ok(!created.agents[0].suite);
  assert.equal(
    await root.locator("[data-fleet-action=stage]:enabled").count(),
    0,
  );
  const checked = await run("suite");
  assert.equal(checked.agents[0].suite.version, 1);
  assert.equal(
    await report("suite").locator("[data-case-result=pass]").count(),
    4,
  );
  await inspect("qualified", report("suite"));
  // Editing an existing agent must not force a rename or overwrite its evidence.
  await root
    .getByRole("button", { name: "Edit definition", exact: true })
    .click();
  await field("outputBytes").fill("8");
  const changed = await run("preview");
  assert.equal(changed.preview.results[0].outcome, "output_limit");
  assert.equal(changed.agents[0].suite.passed, true);
  assert.equal(changed.agents[0].versions.length, 1);
  await field("outputBytes").fill("512");
  const saved = await run("save");
  assert.equal(saved.agents[0].versions.length, 2);
  assert.equal(saved.agents[0].suite, null);
  assert.equal(
    await root.locator("[data-fleet-action=stage]:enabled").count(),
    0,
  );
  const rerun = await run("suite");
  assert.equal(rerun.agents[0].suite.version, 2);
  await run("stage");
  await run("submit");
  const reviewer = await login("reviewer");
  const readOnly = reviewer.locator("#agent-fleet");
  await readOnly.locator("[data-fleet-action=decide]").first().waitFor();
  assert.equal(await readOnly.locator("[data-fleet-action=suite]").count(), 0);
  assert.doesNotMatch(
    await readOnly.textContent(),
    /90 days|wire transfer|Give a short|trains/,
  );
  // Native implicit submit must never select a quota-consuming preview.
  for (const cases of [false, true]) {
    await root.getByRole("button", { name: "New agent", exact: true }).click();
    await field("name").fill(cases ? "Sample" : "Empty");
    if (cases) await action("sample").click();
    const reply = p.waitForResponse((r) =>
      r.url().endsWith("/api/agent-fleet"),
    );
    await field("name").press("Enter");
    const created = await reply;
    assert.equal(created.request().postDataJSON().op, "create");
    assert.equal(created.status(), 200);
    await root.locator("[data-fleet-action=test]").waitFor();
  }
  await root
    .getByRole("button", { name: "Edit definition", exact: true })
    .click();
  await field("instructions").fill("Retain unsaved guidance");
  let accepted = 0;
  await p.route(
    "**/api/agent-fleet",
    async (route) => {
      const reply = await route.fetch();
      if (reply.status() === 200) accepted++;
      await route.abort();
    },
    { times: 1 },
  );
  await action("preview").click();
  await root
    .getByText("Could not confirm preview results.", { exact: true })
    .waitFor();
  assert.equal(accepted, 1);
  assert.equal(
    await field("instructions").inputValue(),
    "Retain unsaved guidance",
  );
  assert.ok(await action("preview").isDisabled());
  assert.ok(await action("save").isDisabled());
  assert.deepEqual(failures, []);
  console.log(
    "Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
