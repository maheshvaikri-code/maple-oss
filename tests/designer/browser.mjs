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
  async function open(role, width = 1440) {
    const p = await browser.newPage({ viewport: { width, height: 900 } });
    p.setDefaultTimeout(5000);
    p.on("pageerror", (error) => errors.push(error.message));
    await p.route("**/*", (route) => {
      if (new URL(route.request().url()).origin === origin)
        return route.continue();
      errors.push("unexpected external request");
      return route.abort();
    });
    await p.goto(origin + "/#token=" + keys[role]);
    await p.locator(".flow-node").first().waitFor();
    assert.ok(!p.url().includes("#"));
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    return p;
  }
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
  const audit = await open("auditor");
  assert.equal(await audit.locator("#save:visible:enabled").count(), 0);
  await audit.locator("#runs").click();
  await audit
    .locator("dialog")
    .getByText(/completed/i)
    .first()
    .waitFor();
  const phone = await open("editor", 390);
  assert.ok(await phone.locator("#save").isVisible());
  assert.deepEqual(errors, []);
  console.log("Designer browser walk passed");
} finally {
  await browser?.close();
  proc.kill();
  rmSync(dir, { recursive: true, force: true });
}
