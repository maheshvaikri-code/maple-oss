import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
import { fitWindow } from "./design-capture.mjs";
import { studioPage } from "./studio-page.mjs";

const button = (box, name) =>
  box.getByRole("button", { name, exact: true, disabled: false });
const press = (box, name) => button(box, name).press("Enter");
const visit = async (page, name) =>
  (await studioPage(page, name)).press("Enter");

// Trigger and await one real shell poll without racing a 30-second timer.
async function checkPaused(page) {
  const snapshots = await page.evaluate(async () => {
    const count = () =>
      performance
        .getEntriesByType("resource")
        .filter((r) => r.name.endsWith("/api/snapshot")).length;
    const before = count();
    await window.pollStudio();
    return count() - before;
  });
  assert.equal(snapshots, 0);
}

async function reflow(box, label) {
  const page = box.page();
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
      await fitWindow(page);
      const overflow = await box.evaluate(async (el, z) => {
        document.documentElement.style.zoom = z;
        el.scrollIntoView({ block: "center", behavior: "instant" });
        await new Promise((done) =>
          requestAnimationFrame(() => requestAnimationFrame(done)),
        );
        return [
          document.documentElement,
          el,
          ...el.querySelectorAll("article, .rt-inspector"),
        ]
          .filter((n) => n.scrollWidth > n.clientWidth + 1)
          .map((n) => [n.tagName, n.scrollWidth, n.clientWidth]);
      }, zoom);
      const name = ["delivery", label, theme, width, zoom].join("-");
      if (process.env.MAPLE_GRAPH_SHOTS)
        await page.screenshot({
          path: join(process.env.MAPLE_GRAPH_SHOTS, name + ".png"),
        });
      assert.deepEqual(overflow, [], name);
    }
  }
  await page.evaluate(() => (document.documentElement.style.zoom = ""));
  await page.setViewportSize({ width: 1440, height: 940 });
}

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
const done = once(lab, "exit");
const failures = [];
const mutations = [];
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    done.then(() => {
      throw Error("Studio lab exited before startup");
    }),
  ]);
  const credentials = JSON.parse(line);
  const secret = credentials.graphApprovalKey;
  assert.ok(secret && secret !== credentials.approvalKey);
  async function login(role) {
    const page = await browser.newPage({
      reducedMotion: "reduce",
      colorScheme: "light",
    });
    page.setDefaultTimeout(15000);
    page.on("pageerror", (e) => failures.push(e.name));
    page.on("request", (request) => {
      if (request.url().includes(secret)) failures.push("Key in URL");
      if (!request.url().endsWith("/api/graph-lifecycle")) return;
      if (!request.headers()["x-maple-project"])
        failures.push("Missing project");
      const { op } = request.postDataJSON();
      if (["propose", "decide", "submit", "approve"].includes(op))
        mutations.push([role, op]);
    });
    const [url, key] = credentials[role];
    await page.addInitScript(() => {
      const schedule = window.setInterval;
      window.setInterval = (callback, delay, ...args) => {
        if (delay === 30000) window.pollStudio = callback;
        return schedule(callback, delay, ...args);
      };
    });
    await page.goto(url);
    await page.getByLabel("Session key").fill(key);
    await page.keyboard.press("Enter");
    return page;
  }

  const author = await login("author");
  const designer = author.locator("#graph-designer");
  const deploy = author.locator("#graph-delivery");
  await author.route(
    "**/api/graph-lifecycle",
    async (route) => {
      await deploy.getByText("Checking project…").waitFor();
      await route.abort();
    },
    { times: 1 },
  );
  await visit(author, "Graph Designer");
  await deploy
    .getByText("Could not load graph activity. Refresh to retry.")
    .waitFor();
  await press(deploy, "Refresh");
  await deploy.getByText("Save a version and simulate it first.").waitFor();
  await designer.locator("#save:enabled").press("Enter");
  await designer.getByText("Saved v1").waitFor();
  await designer.locator("#simulate:enabled").press("Enter");
  const simulation = designer.locator("dialog[open]");
  await press(simulation, "Run simulation");
  await simulation.getByText(/Run 1 · interrupted/).waitFor();
  await author.keyboard.press("Escape");
  await simulation.waitFor({ state: "hidden" });
  await button(deploy, "Request review").waitFor();
  await deploy.getByLabel("Saved version").selectOption("1");
  await deploy
    .locator("button:enabled")
    .filter({ hasText: "Request review" })
    .waitFor();
  await reflow(deploy, "deploy");
  await press(deploy, "Request review");
  await deploy
    .getByText(/pending/i)
    .first()
    .waitFor();
  assert.equal(await designer.locator(".flow-node").count(), 6);

  const reviewer = await login("reviewer");
  const approvals = reviewer.locator("#graph-delivery");
  await visit(reviewer, "Human Approvals");
  const release = approvals
    .locator("article")
    .filter({ hasText: "Approve release" });
  const key = release.getByLabel("Graph approval key");
  assert.equal(await key.getAttribute("type"), "password");
  await release.locator("summary").press("Enter");
  const saved = JSON.parse(await release.locator("pre").innerText());
  assert.equal(saved.graph.name, "invoice_review");
  assert.ok(saved.policy.rules.some((rule) => rule.id === "large_invoice"));
  await release.locator("summary").press("Enter");
  await reflow(approvals, "release");
  await key.fill("incorrect");
  await checkPaused(reviewer);
  assert.equal(await key.inputValue(), "incorrect");
  await press(release, "Approve release");
  await approvals.getByText("Check the graph approval key.").waitFor();
  await key.fill(secret);
  await press(release, "Approve release");
  await release.waitFor({ state: "detached" });

  await press(deploy, "Refresh");
  await deploy
    .getByText(/approved/i)
    .first()
    .waitFor();
  const failCatalog = async (route) => {
    if (route.request().postDataJSON().op !== "catalog")
      return route.continue();
    await route.abort();
  };
  await author.route("**/api/graph-lifecycle", failCatalog);
  await press(deploy, "Workflow Runs");
  const runtime = author.locator("#graph-runtime");
  await button(runtime, "Retry").waitFor();
  await author.unroute("**/api/graph-lifecycle", failCatalog);
  await press(runtime, "Retry");
  await runtime.getByLabel("amount · integer").fill("12500");
  await press(runtime, "Review run");
  await runtime.getByRole("dialog").waitFor();
  await author.keyboard.press("Escape");
  assert.ok(
    await button(runtime, "Review run").evaluate(
      (el) => el === document.activeElement,
    ),
  );
  await press(runtime, "Review run");
  assert.deepEqual(
    JSON.parse(await runtime.locator("dialog pre").textContent()),
    { amount: 12500 },
  );
  const id = await runtime.locator("dialog code").textContent();
  await press(runtime, "Confirm run");
  await runtime
    .getByText("Awaiting independent approval", { exact: true })
    .waitFor();
  assert.equal(await runtime.locator("#runtime-id").textContent(), id);
  await runtime.locator('.rt-next[data-name="issue_payment"]').waitFor();
  await checkPaused(author);
  await reflow(runtime, "waiting");
  await press(approvals, "Refresh");
  const pending = approvals.locator("article").filter({ hasText: id });
  const runKey = pending.getByLabel("Graph approval key");
  assert.ok((await runKey.inputValue()) === "");
  await reflow(approvals, "decision");
  await runKey.fill(secret);
  await press(pending, "Approve run");
  await runtime.locator('.rt-done[data-name="issue_payment"]').waitFor();
  await runtime
    .locator(".rt-progress .chip")
    .filter({ hasText: "Completed" })
    .waitFor();
  assert.ok(
    !(await reviewer.evaluate(
      (key) =>
        JSON.stringify([
          localStorage,
          sessionStorage,
          document.body.innerText,
        ]).includes(key),
      secret,
    )),
  );

  await author.close();
  const fresh = await login("author");
  await visit(fresh, "Workflow Runs");
  const recent = fresh.locator("#graph-delivery");
  const receipt = recent.locator("article").filter({ hasText: id });
  await button(receipt, "Open receipt").waitFor();
  await reflow(recent, "history");
  await press(receipt, "Open receipt");
  const opened = fresh.locator("#graph-runtime");
  await opened
    .locator(".rt-progress .chip")
    .filter({ hasText: "Completed" })
    .waitFor();
  assert.equal(await opened.locator("#runtime-id").textContent(), id);
  await reflow(opened, "receipt");
  assert.deepEqual(mutations, [
    ["author", "propose"],
    ["reviewer", "decide"],
    ["reviewer", "decide"],
    ["author", "submit"],
    ["reviewer", "approve"],
  ]);
  assert.deepEqual(failures, []);
  console.log(
    "Graph lifecycle passed · saved simulation, independent release and run approvals, key retry, reopened receipt, keyboard, themes and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
