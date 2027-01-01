import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
import { studioPage } from "./studio-page.mjs";
import { fitWindow } from "./design-capture.mjs";

const home = mkdtempSync(join(tmpdir(), "workflow-project-"));
const browser = await chromium.launch({ channel: "chrome" });
const errors = [];
const press = (scope, name) =>
  scope
    .getByRole("button", { name, exact: true, disabled: false })
    .press("Enter");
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
            "html,.workflow-project,.workflow-project .panel",
          ),
        ]
          .filter((el) => el.scrollWidth > el.clientWidth + 1)
          .map((el) => [el.className, el.clientWidth, el.scrollWidth]),
      );
      if (process.env.MAPLE_WORKFLOW_SHOTS)
        await page.screenshot({
          path: join(
            process.env.MAPLE_WORKFLOW_SHOTS,
            [label, theme, width, zoom].join("-") + ".png",
          ),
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

async function session(restart) {
  const lab = spawn(
    process.env.PYTHON || "python",
    ["-m", "tests.studio_lab", "--unified", "--graph-home", home],
    {
      cwd: new URL("../../../", import.meta.url),
      stdio: ["pipe", "pipe", "inherit"],
    },
  );
  const done = once(lab, "exit");
  const pages = [];
  try {
    const [line] = await Promise.race([
      once(createInterface({ input: lab.stdout }), "line"),
      done.then(() => {
        throw Error("Lab stopped");
      }),
    ]);
    const keys = JSON.parse(line);
    const scopes = {};
    async function login(role) {
      const [url, token] = keys[role];
      const page = await browser.newPage({
        reducedMotion: "reduce",
        colorScheme: "light",
        viewport: { width: 1440, height: 940 },
      });
      pages.push(page);
      page.setDefaultTimeout(9000);
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(url);
      await page.getByLabel("Session key").fill(token);
      const ready = page.waitForRequest("**/api/snapshot");
      await page.keyboard.press("Enter");
      scopes[role] = (await ready).headers()["x-maple-project"];
      assert.ok(scopes[role]);
      await page.locator("#project-open").waitFor();
      return page;
    }
    const author = await login("author");
    const reviewer = await login("reviewer");
    async function post(role, body, status = 200, scope = scopes[role]) {
      const [url, token] = keys[role];
      const response = await author.request.post(url + "/api/submissions", {
        headers: {
          Origin: url,
          Authorization: "Bearer " + token,
          ...(scope ? { "X-Maple-Project": scope } : {}),
        },
        data: { op: "workflow", ...body },
      });
      assert.equal(response.status(), status, body.action + " " + role);
      return response.json();
    }
    const read = () => post("author", { action: "list" });
    const open = async (page) => {
      const ready = page.waitForResponse(
        (r) =>
          r.url().endsWith("/api/submissions") &&
          r.request().postDataJSON()?.action === "list",
      );
      await (await studioPage(page, "Workflows")).press("Enter");
      assert.equal((await ready).status(), 200);
      return page.locator(".workflow-project");
    };
    const action = async (box, name, action) => {
      const response = box
        .page()
        .waitForResponse(
          (r) =>
            r.url().endsWith("/api/submissions") &&
            r.request().postDataJSON()?.action === action,
        );
      await press(box, name);
      const r = await response;
      assert.equal(r.status(), 200, name);
      return r.json();
    };
    await post("author", { action: "list" }, 403, "");
    const initial = await read();
    assert.equal(initial.persistent, true);
    if (restart) {
      assert.equal(initial.items[0].label, "claims");
      assert.equal(initial.items[0].active, null);
      assert.equal(initial.items[0].pending, null);
      assert.equal(initial.runs.length, 0);
      const box = await open(author);
      await press(box, "Open version");
      await author
        .locator(".workflow-editor")
        .getByLabel("Workflow name")
        .waitFor();
      return;
    }
    assert.equal(initial.items.length, 0);
    const box = await open(author);
    await box.getByLabel("Project label").fill("claims");
    await press(box, "Configure steps");
    const second = author
      .locator(".workflow-editor")
      .getByLabel("Step 2", { exact: true });
    await box.getByLabel("Handler for review").selectOption("uppercase");
    await second.fill("classify");
    await second.fill("classify_more");
    assert.equal(
      await box.getByLabel("Handler for classify_more").inputValue(),
      "uppercase",
    );
    assert.equal(
      await box.getByLabel("Output step").inputValue(),
      "classify_more",
    );
    await press(author.locator(".workflow-editor"), "Remove step 2");
    await press(author.locator(".workflow-editor"), "Undo");
    assert.equal(
      await box.getByLabel("Handler for classify_more").inputValue(),
      "uppercase",
    );
    await second.fill("review");
    await box.getByLabel("Test input").fill("example");
    const preview = await action(box, "Test plan", "preview");
    assert.equal(preview.result.output, "EXAMPLE");
    await capture(author, "configured");
    const saved = await action(box, "Save to project", "save");
    const { id, revision, versions } = saved.items[0];
    assert.ok(versions[0].plan);
    assert.deepEqual((await post("reviewer", { action: "list" })).items, []);
    await post(
      "author",
      { action: "archive", id, revision: revision - 1 },
      409,
    );
    const pending = await action(box, "Request deployment", "propose");
    const decision = {
      action: "decide",
      id,
      revision: pending.items[0].revision,
      approve: true,
    };
    await post("author", { ...decision, key: keys.approvalKey }, 403);
    await post("reviewer", { ...decision, key: "incorrect" }, 403);
    const review = await open(reviewer);
    await capture(reviewer, "release");
    await review.getByLabel("Deployment review key").fill(keys.approvalKey);
    const approved = await action(review, "Approve deployment", "decide");
    assert.equal(approved.items[0].active, 1);
    await action(box, "Refresh library", "list");
    await box.getByLabel("Run input").fill("urgent");
    const result = await action(box, "Run manually", "run");
    assert.equal(result.runs[0].status, "completed");
    assert.equal(result.runs[0].trace.length, 2);
    const replay = await post("author", {
      action: "replay",
      runId: result.runs[0].id,
    });
    assert.deepEqual(replay.result.trace, result.runs[0].trace);
    assert.equal((await read()).runs.length, 1);
    // Pin the second version, deliver one event, then roll back to v1.
    let current = result.items[0];
    const mutate = async (action, fields = {}, role = "author") => {
      const snapshot = await post(role, {
        action,
        id,
        revision: current.revision,
        ...fields,
      });
      current = snapshot.items[0];
      return snapshot;
    };
    const deploy = async (version) => {
      await mutate("propose", { version });
      await mutate(
        "decide",
        { approve: true, key: keys.approvalKey },
        "reviewer",
      );
      assert.equal(current.active, version);
    };
    const { draft, plan } = versions[0];
    plan.trigger = "event";
    plan.event = "claim";
    plan.steps[0].handler = "agent-triage";
    plan.steps[1].source = plan.steps[0].name;
    plan.steps[1].handler = "uppercase";
    plan.steps[1].when = "urgent";
    plan.output = plan.steps[1].name;
    await mutate("save", { label: "claims", draft, plan });
    await deploy(2);
    const event = {
      kind: "event",
      event: "claim",
      nonce: "delivery_one",
      value: "urgent",
    };
    const delivered = await mutate("run", event);
    assert.equal(delivered.runs[0].output, "URGENT");
    await post(
      "author",
      { action: "run", id, revision: current.revision, ...event },
      409,
    );
    await deploy(1);
    assert.equal((await read()).runs.length, 2);
    assert.equal((await read()).items[0].active, 1);
    await action(box, "Refresh library", "list");
    const copies = await action(box, "Duplicate", "save");
    assert.equal(copies.items.length, 2);
    const archived = await action(box, "Archive", "archive");
    assert.equal(archived.items[1].archived, true);
    await action(box, "Unarchive", "unarchive");
    await box.getByLabel("Project label").fill("claims_copy");
    const fork = await action(box, "Save as", "save");
    assert.equal(fork.items[2].label, "claims_copy");
    const builder = author.locator(".workflow-editor");
    await builder
      .getByLabel("Starting workflow")
      .selectOption({ label: "Invoice review" });
    await press(builder, "Start draft");
    await press(box, "Append steps");
    assert.equal(await builder.locator("li").count(), 6);
    assert.equal(
      await box.getByLabel("Handler for review").inputValue(),
      "uppercase",
    );
    await box.getByLabel("Project label").fill("bundle");
    const combined = await action(box, "Save to project", "save");
    assert.equal(combined.items[3].versions[0].plan.steps.length, 6);
    await capture(author, "library");
  } finally {
    await Promise.all(pages.map((p) => p.close()));
    lab.stdin.end("\n");
    assert.equal((await done)[0], 0);
  }
}
try {
  await session(false);
  await session(true);
  assert.deepEqual(errors, []);
  console.log(
    "Workflow projects passed · scoped save, stale edit, independent review, run, replay, restart and expired authority",
  );
} finally {
  await browser.close();
  rmSync(home, { recursive: true, force: true });
}
