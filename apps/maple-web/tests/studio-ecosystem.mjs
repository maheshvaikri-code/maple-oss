import { studioPage } from "./studio-page.mjs";
import { captureViews } from "./design-capture.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
const shots = process.env.MAPLE_UNIFIED_SHOTS;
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
    const nav = await studioPage(p, "Ecosystem");
    await nav.focus();
    await p.keyboard.press("Enter");
    await p.locator(".eco-list button").first().waitFor();
    assert.equal(await p.locator(".eco-list button").count(), 50);
    return p;
  }
  const p = await login("author");
  const select = (id) => p.locator('[data-id="' + id + '"]').click();
  const run = async (op) => {
    if ((await p.locator("#eco-op").inputValue()) !== op)
      await p.locator("#eco-op").selectOption(op);
    const response = p.waitForResponse((r) =>
      r.url().endsWith("/api/ecosystem"),
    );
    await p.locator(".eco-body .primary").click();
    const r = await response;
    assert.equal(r.status(), 200, op + " HTTP " + r.status());
    const value = await r.json();
    await p
      .locator(".eco-bar")
      .getByText("Revision " + value.revision + " ·")
      .waitFor();
    assert.equal(value.result.op, op);
    return value.result.data;
  };
  for (const theme of ["light", "dark"]) {
    if (theme === "dark")
      await p.getByRole("button", { name: "Switch theme" }).click();
    for (const width of [1440, 1280, 640, 390]) {
      await p.setViewportSize({ width, height: 900 });
      assert.ok(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
        theme + width,
      );
      if (shots) await captureViews(p, shots, theme + width);
    }
    await p.setViewportSize({ width: 1280, height: 900 });
    await p.evaluate(() => (document.body.style.zoom = "200%"));
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
      "zoom",
    );
    await p.evaluate(() => (document.body.style.zoom = ""));
  }
  const q = p.getByLabel("Find component");
  await q.fill("zzzzzz");
  await p.getByText("No matches").waitFor();
  await q.clear();
  await select("agents-sdk");
  await p.getByLabel("Agent name").fill("Desk");
  await run("configure");
  assert.equal(await p.getByLabel("Agent name").inputValue(), "Desk");
  await p.locator("#eco-op").selectOption("prompt");
  await p.getByLabel("Template with one").fill("Invalid");
  await p.locator(".eco-body .primary").click();
  await p.getByText(/Check the fields/).waitFor();
  assert.equal(await p.getByLabel("Template with one").inputValue(), "Invalid");
  await p.getByLabel("Template with one").fill("Review {topic}");
  await run("prompt");
  await run("rollback");
  await run("ingest");
  await run("search");
  await run("remember");
  await run("recall");
  const stale = await login("author");
  assert.ok((await run("run")).tokens > 0);
  await stale.locator('[data-id="knowledge"]').click();
  await stale.locator("#eco-op").selectOption("remember");
  await stale.getByLabel("Session note").fill("Keep this draft");
  await stale.locator(".eco-body .primary").click();
  await stale.getByText(/Check the revision/).waitFor();
  assert.ok(await stale.locator(".eco-body .primary").isDisabled());
  await stale.locator("#refresh").click();
  await stale.locator(".eco-bar").getByText("Revision 8 ·").waitFor();
  assert.equal(
    await stale.locator(".eco-detail h2").textContent(),
    "Knowledge",
  );
  assert.equal(await stale.locator("#eco-op").inputValue(), "remember");
  assert.equal(
    await stale.getByLabel("Session note").inputValue(),
    "Keep this draft",
  );
  assert.ok(await stale.locator(".eco-body .primary").isEnabled());
  await stale.close();
  assert.ok((await run("evaluate")).passed);
  await run("deploy");
  await run("smoke");
  await run("revert");
  for (const [id, ops] of Object.entries({
    protocol: ["protocol"],
    scheduler: ["placement"],
    "agent-harness": ["team"],
    connect: ["connectors"],
    workspace: ["applications"],
    "time-travel": ["replay", "branch", "compare"],
    "monitoring-and-operations": ["backup", "restore", "readiness"],
    "management-studio": ["settings"],
  })) {
    await select(id);
    for (const op of ops) await run(op);
  }
  const reviewer = await login("reviewer");
  assert.equal(await reviewer.locator(".eco-grid form").count(), 0);
  assert.ok(
    !(await reviewer.locator(".eco-body").textContent()).includes(
      "Access requires review",
    ),
  );
  await reviewer.getByText(/Recent workspace activity/).click();
  await reviewer.getByText(/#1 · Save agent/).waitFor();
  const ids = await p
    .locator(".eco-list button")
    .evaluateAll((items) => items.map((item) => item.dataset.id));
  let opened = 0;
  for (const id of ids) {
    await select(id);
    await p.locator(".eco-path code").waitFor();
    if (!(await p.locator(".eco-open").count())) continue;
    const label = (await p.locator(".eco-open").textContent()).slice(5, -2);
    await p.locator(".eco-open").click();
    const pageName = await p.locator("main h1").textContent();
    if (pageName === "Workbench") {
      assert.equal(
        await p
          .locator("#workbench > .bench-tools > [aria-pressed=true]")
          .textContent(),
        label,
        id,
      );
    } else assert.equal(pageName, label, id);
    opened++;
    await (await studioPage(p, "Ecosystem")).click();
    await p.locator(".eco-list button").first().waitFor();
  }
  assert.equal(opened, 22);
  await select("graph-designer");
  await p.locator(".eco-open").click();
  await p.locator("#workbench").waitFor();
  assert.equal(
    await p.locator(".bench-tools [aria-pressed=true]").textContent(),
    "Routes",
  );
  let respond;
  const delayed = new Promise((resolve) => {
    respond = resolve;
  });
  await p.route(
    "**/api/ecosystem",
    async (r) => {
      await delayed;
      await r.fulfill({ status: 503, body: "{}" });
    },
    { times: 1 },
  );
  await (await studioPage(p, "Ecosystem")).click();
  try {
    await p.getByText("Reading components…").waitFor();
    assert.equal(await p.locator(".eco-grid form").count(), 0);
    assert.ok(await p.getByLabel("Find component").isDisabled());
  } finally {
    respond();
  }
  await p.getByText(/Could not confirm workspace state/).waitFor();
  assert.equal(await p.locator(".eco-grid form").count(), 0);
  await p.locator("#refresh").click();
  await p.locator(".eco-grid form").waitFor();
  const commands = [];
  await p.route("**/api/ecosystem", async (route) => {
    const body = route.request().postDataJSON();
    if (!body.op) return route.continue();
    commands.push(body.op);
    const reply = await route.fetch();
    assert.equal(reply.status(), 200);
    await route.abort("failed");
  });
  await p.locator("#eco-op").selectOption("remember");
  await p.getByLabel("Session note").fill("Reply lost");
  await p.locator(".eco-body .primary").click();
  await p.getByText(/Could not confirm workspace state/).waitFor();
  await p.locator("#refresh").click();
  await p.getByText(/Draft retained/).waitFor();
  assert.equal(await p.getByLabel("Session note").inputValue(), "Reply lost");
  await p.locator(".eco-bar").getByText("Revision 25 ·").waitFor();
  assert.deepEqual(commands, ["remember"]);
  assert.deepEqual(errors, []);
  console.log(
    "Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
