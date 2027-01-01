import { fitWindow } from "./design-capture.mjs";
import { studioPage } from "./studio-page.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_graph_runtime_lab"],
  {
    cwd: new URL("../../../", import.meta.url),
    stdio: ["pipe", "pipe", "inherit"],
  },
);
const done = once(lab, "exit");
const lines = createInterface({ input: lab.stdout });
const response = async () =>
  JSON.parse(
    (
      await Promise.race([
        once(lines, "line"),
        done.then(() => {
          throw Error("Lab exited");
        }),
      ])
    )[0],
  );
const credentials = await response();
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-gpu"],
});
let submissions = 0;
const failures = [];
async function login(role, interrupt = false) {
  const page = await browser.newPage({
    reducedMotion: "reduce",
    colorScheme: "light",
  });
  page.setDefaultTimeout(10000);
  page.on("pageerror", (error) => failures.push(error.message));
  page.on("request", (request) => {
    if (
      request.url().endsWith("/api/graph-runtime") &&
      request.postDataJSON().op === "submit"
    )
      submissions++;
  });
  const [url, key] = credentials[role];
  await page.goto(url);
  await page.getByLabel("Session key").fill(key);
  await page.keyboard.press("Enter");
  const box = page.locator("#graph-runtime");
  if (interrupt) {
    await page.route(
      "**/api/graph-runtime",
      async (route) => {
        await box.getByText("Loading registered graphs…").waitFor();
        await route.abort();
      },
      { times: 1 },
    );
  }
  await (await studioPage(page, "Graph Designer")).press("Enter");
  if (interrupt) await press(box, "Retry");
  await box.getByLabel("Deployment").waitFor();
  assert.equal(await box.locator(".flow-node").count(), 2);
  return box;
}
async function shots(box, label) {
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
      await page.evaluate(
        (z) => (document.documentElement.style.zoom = z),
        zoom,
      );
      await box.evaluate((el) =>
        el.scrollIntoView({ block: "center", behavior: "instant" }),
      );
      await page.evaluate(
        () =>
          new Promise((r) =>
            requestAnimationFrame(() => requestAnimationFrame(r)),
          ),
      );
      for (const [w, v] of await box.evaluate((el) =>
        [
          document.documentElement,
          el,
          ...el.querySelectorAll(".rt-inspector, dialog[open]"),
        ].map((n) => [n.scrollWidth, n.clientWidth]),
      ))
        assert.ok(
          w <= v + 1,
          JSON.stringify({ label, theme, width, zoom, w, v }),
        );
      if (process.env.MAPLE_GRAPH_SHOTS)
        await page.screenshot({
          path:
            process.env.MAPLE_GRAPH_SHOTS +
            "/" +
            [label, theme, width, zoom].join("-") +
            ".png",
        });
    }
  }
  await page.evaluate(() => (document.documentElement.style.zoom = 1));
}
const press = (box, name) =>
  box.getByRole("button", { name, exact: true }).press("Enter");
async function open(box, id) {
  await box.getByLabel("Run ID").fill(id);
  await press(box, "Open run");
}
try {
  const author = await login("author", true);
  const amount = author.getByLabel("amount · integer");
  await amount.fill("1.2");
  await press(author, "Review run");
  assert.equal(await author.locator("dialog[open]").count(), 0);
  await amount.fill("13257");
  await press(author, "Review run");
  await author.getByRole("dialog").waitFor();
  await author.page().keyboard.press("Escape");
  assert.equal(
    await author.page().evaluate(() => document.activeElement.textContent),
    "Review run",
  );
  assert.equal(submissions, 0);
  await shots(author, "draft");
  await press(author, "Review run");
  // Reopen before the browser delivers the previous dialog's queued close.
  await author.evaluate(async (root) => {
    const dialog = root.querySelector("dialog");
    const closed = new Promise((resolve) =>
      dialog.addEventListener("close", resolve, { once: true }),
    );
    dialog.close();
    root.querySelector(".rt-submit").requestSubmit();
    await closed;
  });
  assert.equal(await author.locator("dialog[open]").count(), 1);
  assert.deepEqual(
    JSON.parse(await author.locator("dialog pre").textContent()),
    { amount: 13257 },
  );
  const id = await author.locator("dialog code").textContent();
  await shots(author, "confirm");
  await press(author, "Confirm run");
  await author
    .getByText("Awaiting independent approval", { exact: true })
    .waitFor();
  assert.equal(await author.locator("#runtime-id").textContent(), id);
  assert.equal(await amount.inputValue(), "");
  await author.getByRole("button", { name: /Release Task/ }).press("Enter");
  assert.match(await author.locator(".rt-next").innerText(), /Release/);
  assert.match(await author.locator(".rt-done").innerText(), /Prepare/);
  await shots(author, "approval");
  await author
    .page()
    .route("**/api/graph-runtime", (route) => route.abort(), { times: 1 });
  await author.getByText("Status out of date").waitFor();
  await press(author, "Refresh status");
  await author
    .getByText("Awaiting independent approval", { exact: true })
    .waitFor();
  await author.page().close();
  const reviewer = await login("reviewer");
  assert.equal(
    await reviewer.getByRole("button", { name: "Review run" }).count(),
    0,
  );
  await open(reviewer, id);
  await reviewer
    .getByText("Awaiting independent approval", { exact: true })
    .waitFor();
  assert.equal(
    await reviewer.getByRole("button", { name: /approve/i }).count(),
    0,
  );
  const approved = response();
  lab.stdin.write("approve " + id + "\n");
  assert.deepEqual(await approved, { approved: true });
  await reviewer.getByText("Completed", { exact: true }).first().waitFor();
  const fresh = await login("author");
  await fresh.getByLabel("amount · integer").fill("32");
  await open(fresh, "missing-run");
  await fresh.getByText("No matching run was found.").waitFor();
  await press(fresh, "Back");
  await open(fresh, id);
  await fresh.locator(".chip").filter({ hasText: "Completed" }).waitFor();
  assert.equal(submissions, 1);
  assert.doesNotMatch(await fresh.innerText(), /13257|lab-private/);
  await press(fresh, "Back");
  assert.equal(await fresh.getByLabel("amount · integer").inputValue(), "32");
  await fresh.page().route(
    "**/api/graph-runtime",
    async (route) => {
      await route.fetch();
      await route.abort();
    },
    { times: 1 },
  );
  await fresh.getByLabel("amount · integer").fill("19");
  await press(fresh, "Review run");
  await press(fresh, "Confirm run");
  await fresh.getByText("Submission unconfirmed").waitFor();
  await press(fresh, "Refresh status");
  await fresh.locator(".chip").filter({ hasText: "Completed" }).waitFor();
  assert.equal(submissions, 2);
  const page = fresh.page();
  await (await studioPage(page, "Workbench")).click();
  await fresh.waitFor({ state: "detached" });
  await page.route(
    "**/api/graph-runtime",
    (route) => route.fulfill({ json: { deployments: [], canSubmit: false } }),
    { times: 1 },
  );
  await (await studioPage(page, "Graph Designer")).click();
  await fresh.getByText("No registered graphs in this workspace.").waitFor();
  assert.deepEqual(failures, []);
  console.log(
    "Graph runtime passed · typed inputs, approval, disconnect, recovery, lost receipt, both themes and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
