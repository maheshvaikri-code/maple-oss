import { fitWindow } from "./design-capture.mjs";
import { studioPage } from "./studio-page.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--unified"],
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
  const shot = async (label) => {
    for (const theme of ["light", "dark"]) {
      await p.emulateMedia({ colorScheme: theme });
      await p.waitForFunction(
        (value) => document.documentElement.dataset.theme === value,
        theme,
      );
      for (const [width, zoom] of [
        [1440, 1],
        [1280, 1],
        [390, 1],
        [1280, 2],
      ]) {
        await p.setViewportSize({ width, height: 940 });
        await p.evaluate(
          (v) => (document.documentElement.style.zoom = v),
          zoom,
        );
        await fitWindow(p);
        const box = await el("dialog").evaluate((d) => [
          d.clientWidth,
          d.scrollWidth,
        ]);
        assert.ok(box[0] >= box[1] - 1, JSON.stringify({ width, zoom, box }));
        if (process.env.MAPLE_PROJECT_SHOTS)
          await p.screenshot({
            path:
              process.env.MAPLE_PROJECT_SHOTS +
              "/" +
              label +
              "-" +
              theme +
              "-" +
              width +
              "-" +
              zoom +
              ".png",
          });
      }
    }
    await p.evaluate(() => (document.documentElement.style.zoom = ""));
  };
  p.on("dialog", (d) => d.accept());
  await open();
  await el("new").click();
  await el("new-name").fill("Finance");
  await shot("create");
  let rejected = 0;
  const intercept = async (route) => {
    if (route.request().postDataJSON().op !== "create") return route.continue();
    rejected++;
    return route.fulfill({ status: 409, json: {} });
  };
  await p.route("**/api/projects", intercept);
  await el("create").click();
  await el("error")
    .filter({ hasText: /Refresh/ })
    .waitFor();
  assert.equal(rejected, 1);
  assert.equal(
    await el("error").evaluate((e) => e === document.activeElement),
    true,
  );
  await p.unroute("**/api/projects", intercept);
  await el("refresh").click();
  await el("message")
    .filter({ hasText: /Draft retained/ })
    .waitFor();
  assert.equal(await el("new-name").inputValue(), "Finance");
  const created = await saved("create", "create");
  const finance = created.projects.find((x) => x.name === "Finance");
  assert.ok(finance);
  await open(reviewer);
  assert.equal(await el("name", reviewer).locator("option").count(), 1);
  assert.equal(await el("new", reviewer).count(), 0);
  await el("close", reviewer).click();
  await el("secrets").click();
  await el("alias").fill("finance-api");
  const withAlias = await saved("add-alias", "secret");
  assert.deepEqual(withAlias.projects.at(-1).environments.development.secrets, [
    "finance-api",
  ]);
  await el("templates").click();
  await el("template-name").fill("Refunds");
  await el("template-text").fill("Check delivery evidence.");
  await saved("save-template", "template");
  await el("target-0").selectOption(created.active);
  const shared = await saved("share-0", "share");
  assert.equal(
    shared.projects[0].environments.development.resources[0].text,
    "Check delivery evidence.",
  );
  await el("manage").click();
  await el("clone-name").fill("Clone");
  const cloned = await saved("clone", "clone");
  const copy = cloned.projects.at(-1);
  assert.deepEqual(copy.environments.development.secrets, []);
  assert.equal(
    copy.environments.development.resources[0].text,
    "Check delivery evidence.",
  );
  await el("manage").click();
  await saved("archive", "archive");
  await saved("restore", "restore");
  await el("name").selectOption(finance.id);
  await el("manage").click();
  await saved("member", "member");
  await el("environment").selectOption("staging");
  await el("quota").click();
  await el("limit").fill("17");
  await saved("budget", "quota");
  await shot("staging");
  await saved("switch", "select");
  await reenter("author");
  assert.match(await el("open").innerText(), /Finance/i);
  assert.match(await el("open").innerText(), /Staging/i);
  await (await studioPage(p, "Agent Harness")).click();
  await p.locator("#h-meter").filter({ hasText: /17/ }).waitFor();
  await p.locator("#h-save").click();
  await p.locator("#h-submit:enabled").waitFor();
  await open();
  await el("environment").selectOption("development");
  await saved("switch", "select");
  await reenter("author");
  await (await studioPage(p, "Agent Harness")).click();
  await p.locator("#h-meter").filter({ hasText: /32/ }).waitFor();
  assert.match(await p.locator("#h-version").innerText(), /No saved/i);
  await open();
  await el("environment").selectOption("staging");
  await saved("switch", "select");
  await reenter("author");
  await (await studioPage(p, "Agent Harness")).click();
  await p.locator("#h-submit:enabled").waitFor();
  await open(reviewer);
  await el("name", reviewer).selectOption(finance.id);
  await el("environment", reviewer).selectOption("staging");
  await saved("switch", "select", reviewer);
  await reenter("reviewer", reviewer);
  assert.match(await el("open", reviewer).innerText(), /Finance/i);
  await open();
  await el("manage").click();
  await saved("member", "member");
  await el("open", reviewer).press("Enter");
  await reviewer.getByLabel("Session key").waitFor();
  await el("new").click();
  await el("new-org").fill("Research");
  await el("new-name").fill("Budget");
  await saved("create", "create");
  assert.equal(await el("org").inputValue(), "Research");
  await el("org").selectOption("northstar");
  await el("audit").click();
  assert.match(await el("dialog").innerText(), /Finance/);
  await el("close").press("Escape");
  assert.equal(
    await el("open").evaluate((b) => b === document.activeElement),
    true,
  );
  assert.deepEqual(failures, []);
  console.log(
    "Studio projects passed · creation, draft recovery, cloning, archive, restore, aliases, sharing, access, quota, staging, isolation, return, revocation, keyboard, themes and reflow",
  );
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await done)[0], 0);
}
