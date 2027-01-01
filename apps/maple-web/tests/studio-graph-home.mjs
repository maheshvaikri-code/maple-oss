import { fitWindow } from "./design-capture.mjs";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { studioPage } from "./studio-page.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const recovery = process.env.MAPLE_TEST_GRAPH_RECOVERY === "1";
const homePath = recovery ? mkdtempSync(join(tmpdir(), "studio-recovery-")) : null;
const storage = homePath
  ? ["--graph-home", homePath, "--recover-graphs"]
  : [];
const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--unified", ...storage],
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
    await page.locator("#project-open").waitFor();
    return page;
  }
  const p = await login("author");
  const reviewer = await login("reviewer");
  const el = (name, page = p) => page.locator("#project-" + name);
  const open = async (page = p) => {
    await el("open", page).press("Enter");
    await el("org", page).waitFor();
  };
  const saved = async (name, op, page = p) => {
    const response = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/projects") &&
        r.request().postDataJSON().op === op,
      { timeout: 25000 },
    );
    await el(name, page).click();
    const reply = await response;
    assert.equal(reply.status(), 200, op);
    if (op !== "select")
      await el("message", page).filter({ hasText: "Changes saved" }).waitFor();
    if (op !== "select") return reply.json();
  };
  const reenter = async (role, page = p) => {
    await page.getByLabel("Session key").fill(credentials[role][1]);
    await page.keyboard.press("Enter");
    await el("open", page).waitFor();
  };
  const visit = async (page, name) => (await studioPage(page, name)).click();
  const hit = (box, name) =>
    box.getByRole("button", { name, exact: true }).click();
  const graph = p.locator("#graph-designer");
  const delivery = p.locator("#graph-delivery");
  const home = graph.locator("#graph-home");
  await visit(p, "Graph Designer");
  await graph.locator("#save:enabled").click();
  await graph.getByText("Saved v1").waitFor();
  await graph.locator("#simulate").click();
  const dialog = graph.locator("dialog[open]");
  await hit(dialog, "Run simulation");
  await dialog.getByText(/Run 1 · interrupted/).waitFor();
  await p.keyboard.press("Escape");
  await hit(delivery, "Request review");
  await visit(reviewer, "Human Approvals");
  const review = reviewer.locator("#graph-delivery");
  await review
    .getByLabel("Graph approval key")
    .fill(credentials.graphApprovalKey);
  await hit(review, "Approve release");
  await review.getByText("Decision recorded.").waitFor();
  await hit(graph, "Project history");
  await home.getByText(
    recovery ? /Runs are saved locally/ : /Registered runs expire/,
  ).waitFor();
  await home.getByLabel("Review note").fill("Verify the payment threshold");
  await hit(home, "Add note");
  await home.getByText("Verify the payment threshold").waitFor();
  await hit(home, "Send to staging");
  await home.getByText(/Ready for staging/).waitFor();
  for (const theme of ["light", "dark"]) {
    await p.emulateMedia({ colorScheme: theme });
    for (const [width, zoom] of [
      [1440, 1],
      [1280, 1],
      [390, 1],
      [1280, 2],
    ]) {
      await p.setViewportSize({ width, height: 940 });
      await fitWindow(p);
      await p.evaluate((z) => (document.documentElement.style.zoom = z), zoom);
      assert.ok(await home.evaluate((d) => {
        const rect = d.getBoundingClientRect();
        return rect.top >= 0 && rect.bottom <= innerHeight;
      }));
      assert.ok(await home.evaluate((d) => d.scrollWidth <= d.clientWidth + 1));
      if (process.env.MAPLE_GRAPH_SHOTS)
        await p.screenshot({
          path: join(
            process.env.MAPLE_GRAPH_SHOTS,
            `project-${theme}-${width}-${zoom}.png`,
          ),
        });
    }
  }
  await p.evaluate(() => (document.documentElement.style.zoom = ""));
  await p.keyboard.press("Escape");
  await graph
    .locator(".flow-node[data-name=manual_review]")
    .press("ArrowRight");
  await graph.getByText(/Draft backed up/).waitFor();
  const second = await login("author");
  await visit(second, "Graph Designer");
  const other = second.locator("#graph-designer");
  await hit(other, "Project history");
  await hit(other.locator("#graph-home"), "Restore draft");
  await other.locator("#save:enabled").waitFor();
  await second.close();
  await graph.locator("#undo").click();
  await open();
  await el("environment").selectOption("staging");
  await saved("switch", "select");
  await reenter("author");
  await visit(p, "Graph Designer");
  await hit(graph, "Project history");
  await hit(home, "Import for review");
  await graph.getByText("Saved v1").waitFor();
  await delivery
    .getByText("Simulate this saved version before requesting review.")
    .waitFor();
  assert.equal(
    await delivery.getByText("approved", { exact: true }).count(),
    0,
  );
  await graph.locator("#new-graph").click();
  const form = graph.locator("dialog[open]");
  await form.getByLabel("Graph name").fill("repair_test");
  await hit(form, "Create draft");
  await graph.getByText(/Draft backed up · 1/).waitFor();
  await hit(graph, "Copy");
  await hit(graph, "Paste");
  await graph.getByText(/Draft backed up · 2/).waitFor();
  await hit(graph, "Project history");
  p.once("dialog", (dialog) => dialog.accept());
  await hit(home, "Restore draft");
  await home.getByText(/Repair the draft JSON/).waitFor();
  const json = home.getByLabel("Draft JSON");
  const draft = JSON.parse(await json.inputValue());
  const copy = Object.keys(draft.graph.nodes).find((n) => n.endsWith("_copy1"));
  assert.ok(copy);
  delete draft.graph.nodes[copy];
  delete draft.positions[copy];
  await json.fill(JSON.stringify(draft));
  p.once("dialog", (dialog) => dialog.accept());
  await hit(home, "Restore draft");
  await home.waitFor({ state: "hidden" });
  const restored = await graph.locator(".flow-node").evaluateAll((nodes) =>
    nodes.map((n) => n.dataset.name).sort(),
  );
  assert.deepEqual(restored, ["review", "start"]);
  assert.deepEqual(failures, []);
  console.log(
    "Graph home passed · draft recovery and repair, comments, promotion, staging isolation and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
  if (homePath) rmSync(homePath, { recursive: true });
}
