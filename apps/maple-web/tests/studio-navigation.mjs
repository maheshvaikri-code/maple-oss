import { captureViews } from "./design-capture.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
const shots = process.env.MAPLE_UNIFIED_SHOTS;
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
  assert.equal(await p.locator("#shortcuts, .desk > nav").count(),0);
  assert.equal(await p.getByRole("navigation").count(),1);
  const labels = await tree.locator("a").allTextContents();
  assert.equal(await tree.locator("details").count(), 10);
  assert.equal(new Set(labels).size, 59);
  await search.fill("xxxx");
  await tree.getByText("No pages found").waitFor();
  await search.press("Escape");
  await search.fill("agent playground");
  await search.press("Enter");
  await p.locator(".eco-body .primary").waitFor();
  assert.equal(await p.locator("#eco-op").inputValue(), "run");
  for (const theme of ["light", "dark"]) {
    if (theme === "dark") await p.locator("#theme").click();
    for (const width of [1440, 1280, 390, 640]) {
      await p.setViewportSize({ width, height: 930 });
      if (width < 880) await tree.locator(".tree-toggle").click();
      assert.ok(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
      );
      if (shots) await captureViews(p, shots, theme + width);
      if (width < 880) {
        await search.press("Escape");
        assert.ok(
          await tree
            .locator(".tree-toggle")
            .evaluate((e) => document.activeElement === e),
        );
      }
    }
    await p.setViewportSize({ width: 1280, height: 900 });
    await p.evaluate(() => (document.body.style.zoom = "200%"));
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
    );
    await p.evaluate(() => (document.body.style.zoom = ""));
  }
  for (const role of ["author", "reviewer"]) {
    const page = role === "author" ? p : await login(role);
    const nav = page.locator(".studio-tree");
    const names = await nav
      .locator("a")
      .evaluateAll((links) => links.map((a) => a.dataset.action.slice(5)));
    assert.equal(names.length, 59);
    for (const name of names) {
      const link = nav.locator('a[data-action="page:' + name + '"]');
      const parent = link.locator("..");
      if (!(await parent.evaluate((e) => e.open)))
        await parent.locator("summary").click();
      await link.click();
      await page
        .getByRole("heading", { level: 1, name, exact: true })
        .waitFor();
      assert.equal(
        await nav.locator("a[aria-current]").getAttribute("data-action"),
        "page:" + name,
      );
      assert.equal(await page.locator("#shortcuts, .desk > nav").count(),0);
      assert.equal(await nav.locator("[aria-current=page]").count(),1);
      if (await page.locator("#ecosystem").count()) {
        await page.locator(".eco-detail h2").waitFor();
        if (role === "reviewer")
          assert.equal(await page.locator(".eco-grid form").count(), 0);
      }
      if (name === "Cost & Tokens")
        assert.equal(
          await page.getByLabel("Chart metric").inputValue(),
          "tokens",
        );
      if (name === "Prompt Library" && role === "author")
        assert.deepEqual(
          await page
            .locator("#eco-op option")
            .evaluateAll((nodes) => nodes.map((n) => n.value)),
          ["prompt", "rollback"],
        );
      if (name === "Running Agents") {
        assert.ok(await page.locator("#findScope").isDisabled());
        await page.locator("#findText").fill("no-match");
        await page.locator("#clearFind").click();
        assert.equal(await page.locator("#findScope").inputValue(), "Active");
        assert.equal(await page.locator("#results").getByText("Expired", {exact:true}).count(),0);
      }
      if (name === "Graph Designer" && role === "author")
        assert.equal(
          await page
            .locator("#workbench > .bench-tools > [aria-pressed=true]")
            .textContent(),
          "Routes",
        );
      if (name === "Documents" && role === "author")
        assert.equal(await page.locator("#eco-op").inputValue(), "ingest");
      if (name === "Human Approvals")
        await page.getByText("Open submissions", { exact: true }).waitFor();
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
        name,
      );
    }
    console.log(role, names.length, "destinations checked");
  }
  await p.route(
    "**/api/ecosystem",
    async (r) => {
      const response = await r.fetch();
      const json = await response.json();
      json.components = json.components.filter((c) => c.id !== "knowledge");
      await r.fulfill({ response, json });
    },
    { times: 1 },
  );
  await search.fill("Documents");
  await search.press("Enter");
  await p.getByText("Component unavailable", { exact: true }).waitFor();
  assert.equal(await p.locator(".eco-body form").count(), 0);
  await search.fill("Access Policies");
  await search.press("Enter");
  const click = (name) => p.getByRole("button", { name, exact: true }).click();
  await click("Add rule");
  await p.getByLabel("Role", { exact: true }).fill("reader");
  await p.getByLabel("Path, e.g. /healthz").fill("/v1/jobs");
  await p.getByLabel("Scope, e.g. health:read").fill("jobs:read");
  await p.getByLabel("Purpose").fill("ops");
  await click("Save to draft");
  await click("Review draft");
  await click("Submit proposal");
  await p.getByText("Proposal submitted", { exact: true }).waitFor();
  assert.equal(await p.locator("main h1").textContent(), "Human Approvals");
  assert.equal(
    await p.locator("#section").textContent(),
    "Governance / Human Approvals",
  );
  assert.equal(
    await tree.locator("a[aria-current]").getAttribute("data-action"),
    "page:Human Approvals",
  );
  assert.deepEqual(errors, []);
  console.log(
    "Studio navigation passed: keyboard, themes, reflow and role boundaries",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0], 0);
}
