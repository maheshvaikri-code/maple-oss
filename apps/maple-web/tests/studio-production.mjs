import { fitWindow } from "./design-capture.mjs";
import { studioPage } from "./studio-page.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_production_fixture"],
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

const failures = [];
async function command(text) {
  const reply = response();
  lab.stdin.write(text + "\n");
  return reply;
}
const visit = async (page, name) =>
  (await studioPage(page, name)).press("Enter");
async function login(role) {
  const page = await browser.newPage({ reducedMotion: "reduce" });
  page.setDefaultTimeout(12000);
  page.on("pageerror", (error) => failures.push(error.message));
  const [url, password] = credentials[role];
  await page.goto(url);
  await page.locator("#username").fill(role);
  await page.locator("#password").fill(password);
  await page.locator("#code").fill((await command(role)).code);
  await page.keyboard.press("Enter");
  await page.getByRole("heading", { name: "Overview", exact: true }).waitFor();
  return page;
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
      if (process.env.MAPLE_PRODUCTION_SHOTS)
        await page.screenshot({
          path:
            process.env.MAPLE_PRODUCTION_SHOTS +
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

try {
  const author = await login("author");
  const reviewer = await login("reviewer");
  const settings = author.locator("#production-runtime");
  const state = async (page, go = false) => {
    const ready = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/graph-runtime") &&
        r.request().postDataJSON().op === "readiness",
    );
    if (go) await visit(page, "Environments");
    else await press(page.locator("#production-runtime"), "Refresh readiness");
    const r = await ready;
    assert.equal(r.status(), 200);
    const data = await r.json();
    assert.equal(data.deployments[0].capability, "invoice@r1");
    assert.ok(!JSON.stringify(data).includes("threshold"));
    return data.deployments[0];
  };
  const start = await state(author, true);
  assert.equal(start.active, false);
  assert.ok(start.ready);
  await command("propose");
  assert.equal((await state(reviewer, true)).pending, true);
  await command("approve");
  assert.equal((await state(author)).active, true);
  await settings.locator("summary").press("Enter");
  await settings.getByText(/Approved · Revision/).waitFor();
  await shots(settings, "active");
  await author.route("**/api/graph-runtime", (route) => route.abort(), {
    times: 1,
  });
  await press(settings, "Refresh readiness");
  await settings.getByText(/Readiness is out of date/).waitFor();
  await press(settings, "Retry");
  await settings.getByText(/Checked at/).waitFor();
  await visit(author, "Workflows");
  const box = author.locator("#graph-runtime");
  await box.getByLabel("amount · integer").fill("23");
  await press(box, "Review run");
  const id = await box.locator("dialog code").textContent();
  await press(box, "Confirm run");
  await box.getByText("Completed", { exact: true }).first().waitFor();
  assert.equal(
    await author.locator(".workflow-project,.workflow-editor").count(),
    0,
  );
  await command("pause");
  await visit(reviewer, "Workflows");
  const read = reviewer.locator("#graph-runtime");
  await read.getByLabel("Run ID").fill(id);
  await press(read, "Open run");
  await read.getByText("Completed", { exact: true }).first().waitFor();
  assert.equal(
    await read.getByRole("button", { name: "Review run" }).count(),
    0,
  );
  assert.ok(!(await read.innerText()).includes("redacted-fixture"));
  assert.equal((await state(author, true)).active, false);
  await shots(settings, "paused");
  assert.deepEqual(failures, []);
  console.log(
    "Production Studio passed · managed MFA, readiness, distinct release roles, durable worker, pause, observer receipt",
  );
} finally {
  await browser.close();
  lab.stdin.end("\n");
  assert.equal((await done)[0], 0);
}
