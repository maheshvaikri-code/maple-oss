import { studioPage } from "./studio-page.mjs";
import { fitWindow } from "./design-capture.mjs";
import { readFile } from "node:fs/promises";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
const shots = process.env.MAPLE_WORKFLOW_SHOTS;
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
  const author = await login("author");
  const visit = async (p, name) => (await studioPage(p, name)).press("Enter");
  const click = (scope, name) =>
    scope
      .getByRole("button", { name, exact: true, disabled: false })
      .press("Enter");
  // Hold the Designer's initial read open while switching pages.
  let release;
  const blocked = new Promise((resolve) => {
    release = resolve;
  });
  const stall = async (route) => {
    await blocked;
    await route.continue();
  };
  await author.route("**/api/graph-designer", stall);
  await visit(author, "Graph Designer");
  await author.locator("#graph-designer[aria-busy]").waitFor();
  try {
    await visit(author, "Workflows");
    assert.equal(await author.locator("main h1").innerText(), "Workflows");
  } finally {
    release();
    await author.unrouteAll({ behavior: "wait" });
  }
  const editor = author.locator(".workflow-editor");
  const queue = author.locator(".workflow-queue");
  const status = editor.locator("#builder-status");
  await queue.getByText(/No submissions/).waitFor();
  let resume;
  const snapshot = new Promise((resolve) => {
    resume = resolve;
  });
  await author.route(
    "**/api/snapshot",
    async (route) => {
      await snapshot;
      await route.continue();
    },
    { times: 1 },
  );
  const reading = author.waitForRequest("**/api/snapshot");
  await author.locator("#refresh").press("Enter");
  await reading;
  try {
    assert.ok(await editor.evaluate((el) => el.closest("main").inert));
  } finally {
    resume();
  }
  await author.locator("#refresh:enabled").waitFor();
  await queue.getByText(/No submissions/).waitFor();
  const firstStep = editor.getByLabel("Step 1", { exact: true });
  await firstStep.fill("");
  await editor.getByLabel("Cost limit in units").fill("7");
  await click(editor, "Save draft");
  await editor.getByText("Saved revision #1").waitFor();
  await firstStep.fill("alternative");
  await firstStep.press("Control+s");
  await editor.getByText("Saved revision #2").waitFor();
  await visit(author, "Overview");
  await visit(author, "Workflows");
  await editor.getByLabel("Saved revisions").selectOption("0");
  await click(editor, "Restore");
  await editor.getByText("Restored revision #1").waitFor();
  assert.equal(await firstStep.inputValue(), "");
  const downloading = author.waitForEvent("download");
  await click(editor, "Download copy");
  const copy = await downloading;
  assert.equal(copy.suggestedFilename(), "ticket.draft.json");
  const bytes = await readFile(await copy.path());
  assert.deepEqual(JSON.parse(bytes), {
    format: "maple.workflow-draft",
    name: "ticket",
    steps: ["", "review"],
    budget: "7",
  });
  await firstStep.fill("temporary");
  await editor
    .getByRole("button", { name: "Download copy" })
    .evaluate((button) => {
      const create = URL.createObjectURL;
      try {
        URL.createObjectURL = () => {
          throw Error("denied");
        };
        button.click();
      } finally {
        URL.createObjectURL = create;
      }
    });
  await editor.getByText(/Could not save/).waitFor();
  assert.equal(await firstStep.inputValue(), "temporary");
  assert.ok(await editor.evaluate((el) => el.hasAttribute("data-dirty")));
  const choose = author.waitForEvent("filechooser");
  await click(editor, "Open draft");
  author.once("dialog", (d) => d.accept());
  await (
    await choose
  ).setFiles({
    name: "draft.json",
    mimeType: "application/json",
    buffer: bytes,
  });
  await editor.getByText("Opened from file").waitFor();
  assert.equal(await firstStep.inputValue(), "");
  assert.equal(
    await editor.getByLabel("Cost limit in units").inputValue(),
    "7",
  );
  assert.ok(
    await editor
      .getByRole("button", { name: "Prepare for review" })
      .isDisabled(),
  );
  await click(editor, "Undo");
  assert.equal(await firstStep.inputValue(), "temporary");
  await editor.getByLabel("Draft file").setInputFiles({
    name: "invalid.json",
    mimeType: "application/json",
    buffer: Buffer.from('{"steps":[]}'),
  });
  await editor.getByText(/Choose a MAPLE draft/).waitFor();
  assert.equal(await firstStep.inputValue(), "temporary");
  let finishCheck;
  const held = new Promise((resolve) => {
    finishCheck = resolve;
  });
  await author.route(
    "**/api/sandbox",
    async (route) => {
      await held;
      await route.continue();
    },
    { times: 1 },
  );
  const pendingCheck = author.waitForRequest("**/api/sandbox");
  await click(editor, "Test budget limits");
  await pendingCheck;
  try {
    await firstStep.fill("changed");
  } finally {
    finishCheck();
  }
  await editor.locator(".workflow-checks button:enabled").waitFor();
  assert.equal(
    await editor.locator(".workflow-checks [role=status]").textContent(),
    "",
  );
  await editor
    .getByLabel("Starting workflow")
    .selectOption({ label: "Invoice review" });
  await click(editor, "Start draft");
  await editor.getByLabel("Cost limit in units").fill("2");
  await click(editor, "Simulate cost");
  await status.getByText(/cost limit/).waitFor();
  assert.deepEqual(await editor.locator(".step-result").allTextContents(), [
    "Simulated",
    "Simulated",
    "Budget stop",
    "Not reached",
  ]);
  await click(editor, "Undo");
  assert.equal(
    await editor.getByLabel("Cost limit in units").inputValue(),
    "4",
  );
  await click(editor, "Redo");
  await editor.getByLabel("Cost limit in units").fill("4");
  await click(editor, "Simulate cost");
  await status.getByText(/Simulation · passed/).waitFor();
  async function capture(page, label) {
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
        await page.evaluate((z) => {
          document.documentElement.style.zoom = z;
          window.scrollTo(0, 0);
        }, zoom);
        const overflow = await page.evaluate(() =>
          [
            ...document.querySelectorAll(
              "html, .workflow-editor, #workbench .panel, dialog[open]",
            ),
          ]
            .filter((el) => el.scrollWidth > el.clientWidth + 1)
            .map((el) => [el.className, el.clientWidth, el.scrollWidth]),
        );
        if (shots)
          await page.screenshot({
            path: shots + "/" + [label, theme, width, zoom].join("-") + ".png",
          });
        assert.deepEqual(
          overflow,
          [],
          label + " " + width + " " + zoom + " " + JSON.stringify(overflow),
        );
      }
    }
    await page.evaluate(() => (document.documentElement.style.zoom = ""));
    await page.setViewportSize({ width: 1440, height: 940 });
  }
  await click(editor, "Test budget limits");
  await editor.getByText("Expected · 4/4 units · passed").waitFor();
  await editor
    .getByText("Expected · 3/3 units · Stopped before record_decision")
    .waitFor();
  await capture(author, "editor");
  await click(editor, "Prepare for review");
  const proposal = author.getByRole("dialog");
  await proposal.getByLabel("Release version").fill("r1");
  await click(proposal, "Prepare proposal");
  await click(proposal, "Submit to lab");
  await proposal.getByText("Submitted for independent review.").waitFor();
  await author.keyboard.press("Escape");
  await click(queue, "Inspect invoice_review r1");
  await editor.getByLabel("Step 1", { exact: true }).fill("revised");
  assert.equal(await editor.locator(".workflow-checks p").count(), 0);
  await click(queue, "Compare with draft");
  await proposal.getByRole("cell", { name: "revised" }).waitFor();
  await capture(author, "compare");
  await click(proposal, "Use as draft");
  assert.equal(
    await editor.getByLabel("Step 1", { exact: true }).inputValue(),
    "receive",
  );
  await click(editor, "Undo");
  assert.equal(
    await editor.getByLabel("Step 1", { exact: true }).inputValue(),
    "revised",
  );
  await click(editor, "Import JSON");
  await proposal.getByLabel("Workflow JSON").fill('{"version":1,"version":1}');
  await click(proposal, "Check definition");
  await proposal.getByText(/unique keys/).waitFor();
  const file = proposal.getByLabel("Workflow file");
  await file.setInputFiles({
    name: "too-large.json",
    mimeType: "application/json",
    buffer: Buffer.alloc(65537),
  });
  await proposal.getByText(/64 KiB/).waitFor();
  const sample = {
    version: 1,
    name: "request",
    inputs: [],
    state: {},
    entry: "route",
    nodes: { route: { next: "__end__" } },
  };
  await proposal.getByLabel("Workflow JSON").fill(
    JSON.stringify({
      ...sample,
      state: { topic: "string" },
      inputs: ["topic"],
    }),
  );
  await click(proposal, "Check definition");
  await proposal.getByText(/Use Graph Designer/).waitFor();
  assert.ok(
    await proposal.getByRole("button", { name: "Use as draft" }).isDisabled(),
  );
  await file.setInputFiles({
    name: "request.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(sample)),
  });
  await proposal.getByText(/Check the definition before using/).waitFor();
  await author.route("**/api/sandbox", (route) => route.abort(), { times: 1 });
  await click(proposal, "Check definition");
  await proposal.getByText(/Your draft is intact/).waitFor();
  await click(proposal, "Check definition");
  await proposal.getByRole("cell", { name: "route", exact: true }).waitFor();
  await click(proposal, "Use as draft");
  assert.equal(
    await editor.getByLabel("Workflow name").inputValue(),
    "request",
  );
  author.once("dialog", (d) => d.dismiss());
  await visit(author, "Graph Designer");
  await editor.waitFor();
  const reviewer = await login("reviewer");
  await visit(reviewer, "Workflows");
  assert.equal(await reviewer.locator(".builder").count(), 0);
  await click(reviewer, "Inspect invoice_review r1");
  await reviewer.getByLabel("Review key").fill(keys.approvalKey);
  await click(reviewer, "Approve proposal");
  await reviewer.getByText("Completed nodes").waitFor();
  await click(queue, "Back to queue");
  await click(queue, "Inspect invoice_review r1");
  await queue
    .getByText("receive → verify_supplier → check_amount → record_decision")
    .waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Workflows passed · author, cost trace, revision, import rejection, comparison, independent approval and completed steps",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
