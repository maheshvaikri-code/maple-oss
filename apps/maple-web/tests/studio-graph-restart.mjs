import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
import { studioPage } from "./studio-page.mjs";

const home = mkdtempSync(join(tmpdir(), "graph-cycle-"));
const browser = await chromium.launch({ channel: "chrome" });
const press = (box, name) =>
  box.getByRole("button", { name, exact: true, disabled: false }).press("Enter");
const visit = async (page, name) =>
  (await studioPage(page, name)).press("Enter");
const errors = [];
let runId, lastKey;

async function session(cycle) {
  const lab = spawn(
    process.env.PYTHON || "python",
    ["-m", "tests.studio_lab", "--unified", "--graph-home", home, "--recover-graphs"],
    { cwd: new URL("../../../", import.meta.url), stdio: ["pipe", "pipe", "inherit"] },
  );
  const done = once(lab, "exit");
  const pages = [];
  try {
    const [line] = await Promise.race([
      once(createInterface({ input: lab.stdout }), "line"),
      done.then(() => { throw Error("Launcher exited before sign-in"); }),
    ]);
    const credentials = JSON.parse(line);
    const key = credentials.graphApprovalKey;
    assert.ok(key && key !== lastKey);
    lastKey = key;
    for (const role of ["author", "reviewer"]) {
      const [url, token] = credentials[role];
      const page = await browser.newPage({ reducedMotion: "reduce" });
      pages.push(page);
      page.setDefaultTimeout(12000);
      page.on("pageerror", (error) => errors.push(error.message));
      await page.goto(url);
      await page.getByLabel("Session key").fill(token);
      await page.keyboard.press("Enter");
      await page.locator("#project-open").waitFor();
    }
    const [author, reviewer] = pages;
    await visit(author, "Graph Designer");
    const graph = author.locator("#graph-designer");
    const delivery = author.locator("#graph-delivery");
    if (!cycle) {
      await graph.locator("#save:enabled").press("Enter");
      await graph.getByText("Saved v1").waitFor();
      await graph.locator("#simulate:enabled").press("Enter");
      const dialog = graph.locator("dialog[open]");
      await press(dialog, "Run simulation");
      await dialog.getByText(/Run 1 · interrupted/).waitFor();
      await author.keyboard.press("Escape");
    }
    await press(delivery, "Request review");
    await delivery.getByText(/pending/i).first().waitFor();
    await visit(reviewer, "Human Approvals");
    const approvals = reviewer.locator("#graph-delivery");
    const release = approvals.locator("article").filter({ hasText: "Approve release" });
    const notice = release.getByText(/Approval restarts this worker/);
    await release.getByLabel("Graph approval key").waitFor();
    assert.equal(await notice.count(), cycle ? 1 : 0);
    await release.getByLabel("Graph approval key").fill(key);
    await press(release, "Approve release");
    await release.waitFor({ state: "detached" });
    await visit(author, "Workflow Runs");
    const runtime = author.locator("#graph-runtime");
    if (!cycle) {
      await runtime.getByLabel("amount · integer").fill("12500");
      await press(runtime, "Review run");
      runId = await runtime.locator("dialog code").textContent();
      assert.ok(runId);
      await press(runtime, "Confirm run");
    } else {
      const receipt = delivery.locator("article").filter({ hasText: runId });
      await press(receipt, "Open receipt");
    }
    if (cycle < 2) {
      await runtime.getByText("Awaiting independent approval", { exact: true }).waitFor();
      assert.equal(await runtime.locator("#runtime-id").textContent(), runId);
      if (!cycle) return;
      await press(approvals, "Refresh");
      await approvals.getByRole("button", { name: "Refresh", exact: true, disabled: false }).waitFor();
      const visitRow = approvals.locator("article").filter({ hasText: runId });
      await visitRow.getByLabel("Graph approval key").fill(key);
      await press(visitRow, "Approve run");
      await approvals.getByText("Decision recorded.", { exact: true }).waitFor();
    }
    await runtime.locator(".rt-progress .chip").filter({ hasText: "Completed" }).waitFor();
    assert.equal(await runtime.locator("#runtime-id").textContent(), runId);
  } finally {
    await Promise.all(pages.map((page) => page.close()));
    lab.stdin.end("\n");
    assert.equal((await done)[0], 0);
  }
}

try {
  for (let cycle = 0; cycle < 3; cycle++) await session(cycle);
  assert.deepEqual(errors, []);
  console.log("Graph restart passed · three launchers, fresh approvals, one invoice and the original receipt");
  rmSync(home, { recursive: true });
} finally {
  await browser.close();
}
