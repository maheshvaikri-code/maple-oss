// Offline Chrome acceptance walk. Reuse the MAPLE Web development dependency.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { once } from "node:events";

const requireWeb = createRequire(
  new URL("../../apps/maple-web/package.json", import.meta.url),
);
const { chromium } = requireWeb("playwright");
const dir = mkdtempSync(join(tmpdir(), "maple-designer-"));
const proc = spawn(
  process.env.PYTHON || "python",
  [
    "-u",
    "-c",
    `
from pathlib import Path
import json,sys
from maple.designer.server import serve
server,keys=serve(Path(sys.argv[1]))
print(json.dumps([server.server_address[1], keys]))
server.serve_forever()
`,
    join(dir, "review.db"),
  ],
  { stdio: ["ignore", "pipe", "inherit"] },
);
let browser;
try {
  const reader = createInterface({ input: proc.stdout });
  const [line] = await once(reader, "line", {
    signal: AbortSignal.timeout(8000),
  });
  const [port, keys] = JSON.parse(line);
  const origin = "http://127.0.0.1:" + port;
  browser = await chromium.launch({ channel: "chrome", headless: true });
  const errors = [];
  async function open(role, width = 1440, empty = false) {
    const p = await browser.newPage({
      viewport: { width, height: 900 },
      hasTouch: width < 600,
    });
    p.setDefaultTimeout(5000);
    p.on("pageerror", (error) => errors.push(error.message));
    await p.route("**/*", (route) => {
      if (new URL(route.request().url()).origin === origin)
        return route.continue();
      errors.push("unexpected external request");
      return route.abort();
    });
    await p.goto(origin + "/#token=" + keys[role]);
    if (empty)
      await p
        .locator("#status")
        .filter({ hasText: "No saved versions yet" })
        .waitFor();
    else await p.locator(".flow-node").first().waitFor();
    assert.ok(!p.url().includes("#"));
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    return p;
  }
  const early = await open("auditor", 1440, true);
  assert.equal(await early.locator("main button:enabled").count(), 0);
  const p = await open("editor");
  if (process.env.MAPLE_DESIGNER_SHOTS)
    await p.screenshot({
      path: join(process.env.MAPLE_DESIGNER_SHOTS, "screen.png"),
    });
  const node = p.locator('[data-name="issue_payment"].flow-node');
  await node.focus();
  await p.keyboard.press("Enter");
  await node.focus();
  const before = await node.boundingBox();
  await p.keyboard.press("ArrowRight");
  await p.waitForFunction(
    (x) =>
      document
        .querySelector('[data-name="issue_payment"].flow-node')
        .getBoundingClientRect().x > x,
    before.x,
  );
  await p.locator("#validate").click();
  await p
    .locator("#status")
    .filter({ hasText: "Graph and policy valid" })
    .waitFor();
  await p.locator("#save").focus();
  await p.keyboard.press("Enter");
  await p.locator("#simulate:enabled").waitFor();
  await p.locator("#simulate").click();
  await p
    .locator("dialog")
    .getByRole("button", { name: "Run simulation" })
    .click();
  await p
    .locator("dialog")
    .getByText(/interrupted/i)
    .first()
    .waitFor();
  await p.keyboard.press("Escape");
  await p.locator("#simulate").click();
  await p.locator("#approve").check();
  await p
    .locator("dialog")
    .getByRole("button", { name: "Run simulation" })
    .click();
  await p
    .locator("dialog")
    .getByText(/completed/i)
    .first()
    .waitFor();
  await p.keyboard.press("Escape");

  await early.locator("#versions").click();
  await early.getByText(/Load v1/).click();
  await early.getByText("State & settings").click();
  assert.equal(
    await early.getByLabel("Workflow ID").inputValue(),
    "invoice_review",
  );
  assert.ok(await early.getByLabel("Workflow ID").isDisabled());
  const stale = await open("editor");
  await p.getByText("State & settings").click();
  const schema = p.getByLabel(/State schema/);
  const state = JSON.parse(await schema.inputValue());
  delete state.amount;
  await schema.fill(JSON.stringify(state));
  await p.getByText("Apply changes").click();
  await p.locator("#panel .rule").first().click();
  assert.equal(
    await p
      .getByRole("combobox", { name: "Condition key", exact: true })
      .inputValue(),
    "amount",
  );
  await p.getByText("Apply changes").click();
  await p
    .locator("#message")
    .filter({ hasText: "Missing state key" })
    .waitFor();
  await p.keyboard.press("Escape");
  await p.locator("#undo").click();
  const rect = await node.boundingBox();
  await p.mouse.move(rect.x + 30, rect.y + 20);
  await p.mouse.down();
  await p.mouse.move(rect.x + 65, rect.y + 22, { steps: 8 });
  await p.mouse.up();
  assert.ok((await node.boundingBox()).x > rect.x + 20);
  await p.locator("#undo").click();
  await p.locator("#simulate:enabled").waitFor();
  const palette = p.locator(".tile");
  await palette
    .first()
    .dragTo(p.locator("#canvas"), { targetPosition: { x: 135, y: 310 } });
  await p.locator('.flow-node[data-name="task_1"]').waitFor();
  await p.locator("#undo").click();
  for (const index of [1, 2]) {
    await palette.nth(index).click();
    await p.locator("#validate").click();
    await p
      .locator("#status")
      .filter({ hasText: "Graph and policy valid" })
      .waitFor();
    await p.locator("#undo").click();
  }
  await p.locator("#panel .rule").first().click();
  await p.getByLabel("Value", { exact: true }).fill("12000");
  await p.getByText("Apply changes").click();
  await p.locator("#save").click();
  await p.locator("#status").filter({ hasText: "Saved v2" }).waitFor();
  await stale.locator(".tile").first().click();
  await stale.locator("#save").click();
  await stale.locator("#status").filter({ hasText: "newer version" }).waitFor();
  await stale.locator("#versions").click();
  await stale.getByText("Compare", { exact: true }).click();
  await stale
    .locator("pre")
    .filter({ hasText: "/policy/rules/0/when/value" })
    .waitFor();
  await stale.keyboard.press("Escape");
  assert.equal(await stale.locator(".flow-node").count(), 7);
  await stale.getByText("Graph JSON").click();
  await stale.locator("textarea").fill("{}");
  await stale.getByText("Validate and import").click();
  await stale.locator("#message.error").waitFor();
  await stale.keyboard.press("Escape");
  assert.equal(await stale.locator(".flow-node").count(), 7);
  const audit = await open("auditor");
  assert.equal(await audit.locator("#save:visible:enabled").count(), 0);
  await audit.locator("#runs").click();
  await audit
    .locator("dialog")
    .getByText(/completed/i)
    .first()
    .waitFor();

  await audit.getByText(/Run 2 · v1/).click();
  await audit.getByText("Inspect pinned version 1").click();
  assert.match(await audit.locator("pre").innerText(), /10000/);
  const rejected = await audit.evaluate(async (token) => {
    const result = await fetch("/api", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + token,
      },
      body: JSON.stringify({ op: "save", document: {}, base: 2 }),
    });
    return result.status;
  }, keys.auditor);
  assert.equal(rejected, 403);
  const phone = await open("editor", 390);
  assert.ok(await phone.locator("#save").isVisible());
  await phone.locator('[data-name="manual_review"].flow-node').tap();
  await phone
    .locator("#panel h2")
    .filter({ hasText: "Manual Review" })
    .waitFor();
  await phone.locator(".tile").first().tap();
  assert.equal(await phone.locator(".flow-node").count(), 7);
  assert.match(
    await phone.locator("main").ariaSnapshot(),
    /button "Manual Review/,
  );
  assert.deepEqual(errors, []);
  console.log("Designer browser walk passed");
} finally {
  await browser?.close();
  proc.kill();
  rmSync(dir, { recursive: true, force: true });
}
