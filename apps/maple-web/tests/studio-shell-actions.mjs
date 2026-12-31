import { studioPage } from "./studio-page.mjs";
import { readFile } from "node:fs/promises";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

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
  const p = await login("author");
  const tree = p.locator(".studio-tree");
  const search = tree.getByLabel("Find a page");
  assert.equal(await p.locator("#shortcuts, .desk > nav").count(), 0);
  assert.equal(await p.getByRole("navigation").count(), 1);

  const button = (name) => p.getByRole("button", { name, exact: true });
  const expectPage = async (name) => {
    await p.getByRole("heading", { level: 1, name, exact: true }).waitFor();
    assert.equal(
      await tree.locator("[aria-current=page]").getAttribute("data-action"),
      "page:" + name,
    );
  };
  const visit = async (name) => {
    await (await studioPage(p, name)).click();
    await expectPage(name);
  };
  await visit("Agents");
  await button("Inspect agent").first().click();
  await p
    .getByRole("dialog")
    .getByText("Capabilities", { exact: true })
    .waitFor();
  await p.keyboard.press("Escape");
  await button("Assigned runs").first().click();
  await expectPage("Workflow Runs");
  await p.getByText(/Assigned to/).waitFor();
  await button("Clear filters").click();
  await button("View run").last().click();
  const download = p.waitForEvent("download");
  await button("Export run").click();
  const report = await download;
  assert.equal(report.suggestedFilename(), "maple-run.json");
  const data = JSON.parse(await readFile(await report.path(), "utf8"));
  assert.ok(data.tasks.length > 0 && data.workflow && data.id);
  assert.ok(!JSON.stringify(data).includes(keys.author[1]));
  await p.keyboard.press("Escape");
  await visit("Health");
  await button("Check health").click();
  await p
    .locator("#health-checks")
    .getByText("Agent leases", { exact: true })
    .waitFor();
  await visit("Observe");
  await p.locator(".ops-trigger").first().click();
  await p.locator(".ops-span").first().waitFor();
  await button("Errors only").click();
  await expectPage("Observe");
  for (const page of ["Ecosystem", "Capabilities", "Workbench"]) {
    await (await studioPage(p, page)).press("Enter");
    await p
      .getByRole("heading", { level: 1, name: page, exact: true })
      .waitFor();
    assert.equal(
      await tree.locator("[aria-current=page]").getAttribute("data-action"),
      page,
    );
  }
  await p.setViewportSize({ width: 390, height: 844 });
  await visit("Running Agents");
  assert.equal(
    await tree.locator(".tree-toggle").getAttribute("aria-expanded"),
    "false",
  );
  await button("Inspect agent").first().press("Enter");
  await p.getByRole("dialog").waitFor();
  assert.ok(
    await p.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  );
  await p.keyboard.press("Escape");
  assert.deepEqual(errors, []);
  console.log(
    "Single navigation, agent inspection, scoped run export, health checks, traces and mobile access passed.",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
