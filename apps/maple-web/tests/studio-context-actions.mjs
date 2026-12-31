import { captureViews } from "./design-capture.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
const shots = process.env.MAPLE_CONTEXT_SHOTS;
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-gpu"],
});
const lab = spawn(process.env.PYTHON || "python", ["-m", "tests.studio_lab"], {
  cwd: new URL("../../../", import.meta.url),
  stdio: ["pipe", "pipe", "inherit"],
});
const finished = once(lab, "exit");
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    finished.then(() => {
      throw Error("Lab stopped");
    }),
  ]);
  const [url, key] = JSON.parse(line).author;
  const p = await browser.newPage({
    viewport: { width: 1440, height: 940 },
    colorScheme: "light",
    reducedMotion: "reduce",
  });
  p.setDefaultTimeout(5000);
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto(url);
  await p.getByLabel("Session key").fill(key);
  await p.keyboard.press("Enter");
  const section = p.locator(".scope-review");
  const search = p.locator(".studio-tree").getByLabel("Find a page");
  async function visit(name) {
    await search.fill(name);
    await search.press("Enter");
    await p.getByRole("heading", { name, exact: true, level: 1 }).waitFor();
    await section.waitFor();
  }
  const filter = section.locator("select");
  const find = section.getByLabel("Search records");
  const button = (name) => section.getByRole("button", { name, exact: true });
  await visit("Notifications");
  await filter.selectOption("Lease");
  await section.getByText("No matches.", { exact: false }).waitFor();
  await filter.selectOption("Policy review");
  await button("Inspect proposal").press("Enter");
  await p.locator("dialog[open]").waitFor();
  await p.keyboard.press("Escape");
  await visit("Organizations");
  await filter.selectOption("Workspace workflows");
  await find.fill("supplier-screening");
  await button("Inspect run").click();
  await p.locator("dialog[open]").waitFor();
  await p.keyboard.press("Escape");
  await visit("Users & Roles");
  await find.fill("mira");
  assert.equal(await section.locator("li").count(), 1);
  assert.match(await section.innerText(), /GET \/healthz/);
  await visit("Authentication");
  await button("Verify session").click();
  await section.getByText(/Confirmed · northstar/).waitFor();
  await visit("Environments");
  await button("Check for changes").click();
  await section.getByText(/No changes/).waitFor();
  await visit("Feature Controls");
  await filter.selectOption("Unavailable");
  await section.getByText("Cluster monitoring").waitFor();
  await visit("Infrastructure");
  const sample = button("Sample sources");
  await sample.click();
  await section.getByText("runtime", { exact: true }).waitFor();
  await p.route("**/api/operations", (r) => r.fulfill({ status: 503 }), {
    times: 1,
  });
  await sample.press("Enter");
  await section.getByText(/Previous result shown/).waitFor();
  await section.getByText("runtime", { exact: true }).waitFor();
  await sample.press("Enter");
  await section.getByText(/Checked at/).waitFor();
  await visit("Compliance");
  await filter.selectOption("Due within 7 days");
  assert.equal(await section.locator("li").count(), 3);
  await visit("Guardrails");
  assert.equal(await section.getByText("Meets clearance").count(), 3);
  await section.getByLabel("Check coverage").selectOption("7");
  assert.equal(await section.getByText("Expires before check date").count(), 3);
  await visit("Audit Logs");
  await filter.selectOption("east");
  await section.getByText("11.11%").waitFor();
  for (const theme of ["light", "dark"]) {
    if (theme === "dark") await p.locator("#theme").click();
    for (const name of [
      "Audit Logs",
      "Organizations",
      "Guardrails",
      "Compliance",
    ]) {
      await visit(name);
      for (const width of [1440, 1280, 390, 640]) {
        await p.setViewportSize({ width, height: 940 });
        await p.evaluate(
          (zoom) => (document.body.style.zoom = zoom),
          width === 640 ? "200%" : "",
        );
        assert.ok(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1,
          ),
          name + width,
        );
        if (shots)
          await captureViews(
            p,
            shots,
            name.replaceAll(" ", "") + theme + width,
          );
      }
      await p.evaluate(() => (document.body.style.zoom = ""));
      await p.setViewportSize({ width: 1440, height: 940 });
    }
  }
  // Exercise read-only and absent evidence without granting additional authority.
  await p.route("**/api/snapshot", async (route) => {
    const response = await route.fetch();
    const json = await response.json();
    await route.fulfill({
      response,
      json: { ...json, role: "reader", rules: [], nodes: {}, grants: [] },
    });
  });
  await p.locator("#refresh").click();
  await p.locator("#role").filter({ hasText: "reader" }).waitFor();
  await visit("Guardrails");
  await section.getByText("No published rules to check.").waitFor();
  assert.equal(await p.getByRole("button", { name: "Add grant" }).count(), 0);
  await visit("Audit Logs");
  await section.getByText("No retained decisions.").waitFor();
  await visit("Users & Roles");
  await section.getByText("No records in this sample.").waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Studio context passed · 10 destinations, scoped checks, retry, themes and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
