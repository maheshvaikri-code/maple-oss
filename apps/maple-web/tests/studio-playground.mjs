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
        if (label === "practice") {
          const panelBounds = await p.evaluate(() =>
            [
              "#managed-playground",
              "#ecosystem .eco-detail",
              "#managed-playground h2",
              ".eco-body h2",
            ].map((s) => {
              const { left, right } = document
                .querySelector(s)
                .getBoundingClientRect();
              return { left, right };
            }),
          );
          assert.deepEqual(panelBounds[0], panelBounds[1]);
          assert.equal(panelBounds[2].left, panelBounds[3].left);
          assert.ok(panelBounds[2].left - panelBounds[0].left >= 16);
        }
        await anchor.evaluate((el) => el.scrollIntoView({ block: "start" }));
        assert.ok(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1,
          ),
          [label, width, zoom].join(" "),
        );
        if (process.env.MAPLE_PLAYGROUND_SHOTS) {
          await fitWindow(p);
          await p.screenshot({
            path:
              process.env.MAPLE_PLAYGROUND_SHOTS +
              "/" +
              [label, theme, width, zoom].join("-") +
              ".png",
          });
        }
      }
    }
    await p.evaluate(() => (document.documentElement.style.zoom = ""));
  }
  const pg = p.locator("#managed-playground");
  const input = (name) => pg.locator('[name="' + name + '"]');
  const button = (name) => pg.getByRole("button", { name, exact: true });
  const current = pg.locator(".pg-current");
  const baseline = pg.locator(".pg-baseline");
  async function visit(page = p) {
    await (await studioPage(page, "Agent Playground")).press("Enter");
    await page
      .getByRole("heading", { name: "Agent Playground", exact: true, level: 1 })
      .waitFor();
  }
  async function preview(label, expected) {
    await pg.locator("button:enabled").filter({ hasText: label }).waitFor();
    const response = p.waitForResponse(
      (r) =>
        r.url().endsWith("/api/agent-fleet") &&
        r.request().postDataJSON().op === "preview",
    );
    await button(label).press("Enter");
    const result = await response;
    assert.equal(result.status(), 200);
    await current.getByText(expected, { exact: false }).first().waitFor();
    assert.ok(
      await button(label).evaluate((el) => document.activeElement === el),
    );
    return result.json();
  }
  await visit();
  await pg
    .getByText(/No .*agents|Create .*agent/i)
    .first()
    .waitFor();
  await p.locator(".eco-task").waitFor();
  await (await studioPage(p, "Agents")).click();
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
  const cases = [
    ["Grounded answer", "warranty", "answer", "90 days"],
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
  await run("create");
  await root
    .getByRole("button", { name: "Edit definition", exact: true })
    .click();
  await field("reference").fill("Warranty lasts 120 days.");
  await field("caseContains").first().fill("120 days");
  await run("save");
  const saved = await run("suite");
  assert.equal(saved.agents[0].suite.passed, true);

  await visit();
  await input("topic").fill(" ");
  assert.ok(await button("Run preview").isDisabled());
  for (const length of [127, 128, 129]) {
    await input("topic").fill("é".repeat(63) + "x".repeat(length - 126));
    assert.equal(await button("Run preview").isDisabled(), length > 128);
  }
  await input("topic").fill("warranty");
  await input("topic").press("Enter");
  await input("contains").fill("90 days");
  await input("version").selectOption("1");
  const first = await preview("Run preview", "1/1 passed");
  assert.match(await current.innerText(), /90 days/);
  assert.equal(first.limits.used, saved.limits.used + 1);
  await input("version").selectOption("2");
  await input("topic").fill("warranty");
  await input("contains").fill("90 days");
  await preview("Run preview", "0/1 passed");
  await input("baseline").selectOption("1");
  assert.match(await baseline.innerText(), /90 days/);
  assert.match(await current.innerText(), /120 days/);
  await inspect("comparison", pg);

  await input("model").selectOption("detailed");
  const suite = await preview("Preview suite", "4/4 passed");
  assert.equal(suite.limits.used, first.limits.used + 5);
  assert.deepEqual(suite.agents, saved.agents);
  assert.deepEqual(
    suite.preview.results.map((r) => r.outcome),
    ["answer", "refuse", "missing", "input_limit"],
  );
  assert.ok(suite.preview.results.every((r) => r.trace.includes("detailed")));
  await inspect("suite", current);

  await input("tool").selectOption("none");
  await input("topic").fill("warranty");
  const missing = await preview("Run preview", "0/1 passed");
  assert.equal(missing.preview.results[0].outcome, "missing");
  assert.deepEqual(missing.agents, saved.agents);
  await button("Clear history").press("Enter");
  assert.doesNotMatch(
    await pg.innerText(),
    /0\/1 passed|4\/4 passed|Results below/,
  );

  // The lab accepts this request, but the browser loses the receipt.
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
  await input("topic").fill("warranty");
  await button("Run preview").click();
  await pg
    .getByText(/could not|refresh .*before|unable|unconfirmed/i)
    .first()
    .waitFor();
  assert.equal(accepted, 1);
  assert.ok(await button("Run preview").isDisabled());
  assert.equal(await input("topic").inputValue(), "warranty");
  await button("Refresh agents").press("Enter");
  await pg
    .locator("button:enabled")
    .filter({ hasText: "Run preview" })
    .waitFor();
  assert.equal(await input("topic").inputValue(), "warranty");
  const recovered = await preview("Preview suite", "3/4 passed");
  assert.equal(recovered.limits.used, missing.limits.used + 5);
  assert.deepEqual(recovered.agents, saved.agents);

  await (await studioPage(p, "Agents")).click();
  await action("test").waitFor();
  await visit();
  await input("topic").waitFor();
  assert.doesNotMatch(await pg.innerText(), /3\/4 passed/);
  // Replay an older revision against the actual lab and require a fresh read.
  await p.route(
    "**/api/agent-fleet",
    async (route) => {
      const body = route.request().postDataJSON();
      await route.continue({
        postData: JSON.stringify({ ...body, revision: saved.revision }),
      });
    },
    { times: 1 },
  );
  const rejected = p.waitForResponse((r) =>
    r.url().endsWith("/api/agent-fleet"),
  );
  await button("Run preview").click();
  assert.equal((await rejected).status(), 409);
  await pg
    .locator("[role=status]")
    .filter({ hasText: /refresh/i })
    .waitFor();
  assert.ok(await button("Run preview").isDisabled());
  assert.ok(await button("Preview suite").isDisabled());
  await button("Refresh agents").click();
  const retried = await preview("Run preview", "1/1 passed");
  assert.equal(retried.limits.used, recovered.limits.used + 1);
  assert.deepEqual(retried.agents, saved.agents);

  // Exercise the separate shared agent after a managed preview on the same page.
  const practice = p.locator("#ecosystem");
  const actionMenu = practice.locator("#eco-op");
  const topic = practice.locator('[name="topic"]');
  const send = practice.locator(".eco-task .primary");
  const evidence = practice.locator(".eco-evidence");
  async function practiceStep(op, expected, control = send) {
    const response = p.waitForResponse(
      (r) =>
        r.url().endsWith("/api/ecosystem") &&
        r.request().postDataJSON().op === op,
    );
    await control.press("Enter");
    assert.equal((await response).status(), 200);
    await p.locator("#ecosystem:not([aria-busy]) .eco-task").waitFor();
    assert.match(await evidence.innerText(), expected);
    await pg
      .locator("button:enabled")
      .filter({ hasText: "Refresh agents" })
      .waitFor();
  }
  await p.locator("#ecosystem:not([aria-busy]) .eco-task").waitFor();
  await topic.fill("warranty");
  await practiceStep("run", /No matching evidence/);
  assert.equal(await actionMenu.inputValue(), "run");
  assert.equal(await topic.inputValue(), "warranty");
  assert.match(await evidence.innerText(), /Try “access”/);
  await topic.fill("é".repeat(65));
  assert.equal(await topic.evaluate((el) => el.checkValidity()), false);
  await topic.fill("access");
  await practiceStep("run", /access-guide#1/);
  assert.equal(
    await p.evaluate(() => document.activeElement.textContent),
    "Agent response",
  );
  await inspect("practice", practice);
  await practiceStep(
    "evaluate",
    /Evaluation passed/,
    practice.getByRole("button", { name: "Evaluate last run", exact: true }),
  );
  await practiceStep("deploy", /Staging check/);
  await practiceStep("smoke", /Staging check/);
  await actionMenu.selectOption("revert");
  await practiceStep("revert", /Staged agent\s+None/);
  assert.deepEqual(failures, []);
  await p.route(
    "**/api/agent-fleet",
    (route) => route.fulfill({ json: { ...retried, workspace: "different" } }),
    { times: 1 },
  );
  await button("Refresh agents").press("Enter");
  await pg.waitFor({ state: "hidden" });
  assert.equal(await pg.textContent(), "");
  const reviewer = await login("reviewer");
  await visit(reviewer);
  await reviewer.locator("#ecosystem .eco-body h2").waitFor();
  assert.equal(await reviewer.locator("#managed-playground").count(), 0);
  assert.doesNotMatch(
    await reviewer.locator("main").innerText(),
    /120 days|wire transfer/,
  );
  assert.deepEqual(failures, []);
  console.log(
    "Playground passed · version comparison, temporary bindings, suite, UTF-8, work accounting, stale revision, lost receipt, history, reviewer isolation, themes, zoom and mobile",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
