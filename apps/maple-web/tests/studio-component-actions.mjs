import { captureViews } from "./design-capture.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
const shots = process.env.MAPLE_COMPONENT_SHOTS;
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
  await visit("Backups");
  await op.selectOption("restore");
  assert.ok(await submit.isDisabled());
  await run("backup", /bytes/);
  await run("restore", /Verified/);
  await visit("Tools");
  await p.locator('[name="tool"]').selectOption("disabled");
  await run("configure", /disabled/);
  await visit("Agent Playground");
  await run("run", /Lookup disabled/);
  await run("evaluate", /Evaluation failed/);
  await op.selectOption("deploy");
  assert.ok(await submit.isDisabled());
  await visit("Tools");
  await p.locator('[name="tool"]').selectOption("enabled");
  await run("configure", /enabled/);
  await visit("Documents");
  await run("ingest", /policy/);
  await visit("Retrieval & RAG");
  await run("search", /access-guide#1/);
  await run("run", /policy#1.*lookup/s);
  await run("evaluate", /Evaluation passed/);
  await visit("Agent Playground");
  await run("deploy", /Scout/);
  await visit("Deployment");
  await run("smoke", /access-guide/);
  await run("readiness", /Blocked/);
  await visit("Time Travel");
  await run("replay", /Alder/);
  await run("branch", /800/);
  await run("compare", /Original → branch/);
  await visit("Worker Pools");
  await run("placement", /east/i);
  await visit("Schedules");
  await run("placement", /Wave 1/);
  await visit("MAPLE Workspace");
  await run("applications", /receipt/);
  await visit("Web Network");
  await run("applications", /review/);
  await visit("MCP Servers");
  assert.doesNotMatch(await evidence.innerText(), /receipt/);
  await run("connectors", /Sample in stock/);
  await visit("Channels");
  assert.match(await evidence.innerText(), /Not attempted/);
  await visit("Agent Harness");
  await run("team", /withheld/);
  await visit("Quotas");
  await p.locator('[name="limit"]').fill("45");
  await run("settings", /45/);
  await visit("Memory");
  await p.locator("textarea[name=text]").fill("access draft");
  await p.route("**/api/ecosystem", (r) => r.fulfill({ status: 409 }), {
    times: 1,
  });
  await submit.click();
  await p.getByText(/Refresh before submitting again/).waitFor();
  await p.locator("#refresh").click();
  await p.getByText(/Draft retained/).waitFor();
  assert.equal(
    await p.locator("textarea[name=text]").inputValue(),
    "access draft",
  );
  await run("remember", /access draft/);
  await visit("Agent Playground");
  await run("run", /access draft/);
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
  assert.deepEqual(errors, []);
  console.log("Studio component actions passed");
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
