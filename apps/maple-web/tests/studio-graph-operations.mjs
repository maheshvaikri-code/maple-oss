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
      const name = ["operations", label, theme, width, zoom].join("-");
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
    });
    const [url, key] = credentials[role];
    await page.goto(url);
    await page.getByLabel("Session key").fill(key);
    await page.keyboard.press("Enter");
    return page;
  }

  const author = await login("author");
  const designer = author.locator("#graph-designer");
  const deploy = author.locator("#graph-delivery");
  await visit(author, "Graph Designer");
  await deploy.getByText("Save a version and simulate it first.").waitFor();
  await designer.locator("#save:enabled").press("Enter");
  await designer.getByText("Saved v1").waitFor();
  await designer.locator("#simulate:enabled").press("Enter");
  const simulation = designer.locator("dialog[open]");
  await press(simulation, "Run simulation");
  await simulation.getByText(/Run 1 · interrupted/).waitFor();
  await author.keyboard.press("Escape");
  await simulation.waitFor({ state: "hidden" });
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
  await key.fill(secret);
  await press(release, "Approve release");
  await release.waitFor({ state: "detached" });

  const controls = reviewer.locator("#graph-operations");
  const refresh = () => press(controls, "Refresh workers");
  await refresh();
  await controls.getByText(/Worker running/).waitFor();
  const manage = controls.getByText("Manage worker", { exact: true });
  const credential = controls.getByLabel("Worker approval key");
  await manage.press("Enter");
  await credential.fill("wrong");
  await press(controls, "Disable submissions");
  await controls.getByText("Check the graph approval key.").waitFor();
  assert.equal(await credential.inputValue(), "");
  await reflow(controls, "manage");
  await credential.fill(secret);
  await press(controls, "Disable submissions");
  await controls.getByText(/Submissions blocked/).waitFor();
  assert.ok(
    await controls
      .getByRole("status")
      .evaluate((el) => el === document.activeElement),
  );
  async function change(label, expect) {
    await manage.press("Enter");
    await controls
      .getByRole("combobox", { name: "Action" })
      .selectOption({ label });
    await credential.fill(secret);
    await press(controls, label);
    await controls.getByText(expect).waitFor();
  }
  await change("Pause worker", /Worker stopped/);
  await change("Resume worker", /Worker running/);
  await change("Enable submissions", /Submissions enabled/);
  await press(deploy, "Refresh");
  await press(deploy, "Workflow Runs");
  const runtime = author.locator("#graph-runtime");
  await runtime.getByLabel("amount · integer").fill("12500");
  await press(runtime, "Review run");
  await press(runtime, "Confirm run");
  await runtime
    .getByText("Awaiting independent approval", { exact: true })
    .waitFor();
  await refresh();
  await controls.getByText(/Run timing · 1/).press("Enter");
  await controls.getByText(/ms to last event/).press("Enter");
  await controls.getByText("submit · +0 ms").waitFor();
  await reflow(controls, "timing");
  const readonly = author.locator("#graph-operations");
  await readonly.getByText(/Worker running/).waitFor();
  assert.equal(await readonly.locator("input").count(), 0);
  await reviewer.route("**/api/graph-lifecycle", (r) => r.abort(), {
    times: 1,
  });
  await refresh();
  await controls.getByText(/Could not load workers/).waitFor();
  await refresh();
  await controls.getByText(/Worker running/).waitFor();
  await visit(author, "Observe");
  await readonly.getByText("Graph performance").waitFor();
  await readonly.getByText(/Run timing · 1/).waitFor();
  await visit(reviewer, "Evals");
  await controls.getByText("Graph evaluations").waitFor();
  await controls.getByText(/No component suite attached/).waitFor();
  assert.equal(await controls.locator("input").count(), 0);
  assert.deepEqual(failures, []);
  console.log(
    "Worker controls passed · independent key, pause, resume, admission, event timing, retry, themes and keyboard",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
