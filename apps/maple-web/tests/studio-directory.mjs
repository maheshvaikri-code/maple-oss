// Private PostgreSQL and SQLite. No site credentials or public providers.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright";
import { fitWindow } from "./design-capture.mjs";
import { totp } from "./studio-totp.mjs";

const shots = process.env.MAPLE_DIRECTORY_SHOTS;
if (shots) await mkdir(shots, { recursive: true });
const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--directory"],
  {
    cwd: new URL("../../../", import.meta.url),
    stdio: ["pipe", "pipe", "inherit"],
  },
);
const done = once(lab, "exit");
const button = (p, name) => p.getByRole("button", { name, exact: true });
let browser;
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    done.then(() => {
      throw Error("Directory lab stopped");
    }),
  ]);
  const profiles = JSON.parse(line);
  browser = await chromium.launch({
    channel: "chrome",
    args: ["--disable-gpu"],
  });
  const errors = [];
  const session = new Map();
  async function open(role) {
    const config = profiles[role];
    const p = await browser.newPage({
      reducedMotion: "reduce",
      serviceWorkers: "block",
      viewport: { width: 1440, height: 940 },
    });
    p.setDefaultTimeout(6000);
    p.on("pageerror", () => errors.push("page error"));
    p.on("request", (req) => {
      if (new URL(req.url()).origin !== config.url) errors.push("outside lab");
    });
    await p.goto(config.url);
    await p.getByLabel("Username").fill(config.username);
    await p.getByLabel("Password").fill(config.password);
    await p.getByLabel("Authenticator code").fill(await totp(config.setup_key));
    const login = p.waitForResponse(
      (r) => r.url() === config.url + "/auth/login",
    );
    await p.keyboard.press("Enter");
    const reply = await login;
    assert.equal(reply.status(), 200);
    session.set(role, (await reply.json()).token);
    await p.locator("main h1").waitFor();
    return p;
  }
  const a = await open("author");
  const r = await open("reviewer");
  const p = await open("administrator");
  const nav = (name) => button(p.locator("nav"), name).click();
  const row = (text) =>
    p.locator(".directory-row").filter({ hasText: text }).first();
  const dialog = p.getByRole("dialog");
  async function save() {
    const sent = p.waitForResponse((res) =>
      res.url().endsWith("/api/directory"),
    );
    await dialog.locator("button[type=submit]").click();
    assert.equal((await sent).status(), 200);
    await dialog.waitFor({ state: "hidden" });
  }
  async function capture(label) {
    const size = await p.evaluate(() => [
      document.documentElement.scrollWidth,
      document.documentElement.clientWidth,
    ]);
    assert.ok(size[0] <= size[1] + 1, label + " overflow " + size);
    if (shots) {
      await fitWindow(p);
      await p.screenshot({ path: shots + "/" + label + ".png" });
    }
  }
  await nav("Users");
  await row("author").waitFor();
  for (const theme of ["light", "dark"]) {
    await p.emulateMedia({ colorScheme: theme });
    await p.waitForFunction(
      (c) => document.documentElement.dataset.theme === c,
      theme,
    );
    for (const [width, zoom] of [
      [1440, 1],
      [1280, 1],
      [390, 1],
      [1280, 2],
    ]) {
      await p.setViewportSize({ width, height: 940 });
      await p.evaluate((z) => (document.documentElement.style.zoom = z), zoom);
      await capture("users-" + theme + "-" + width + "-" + zoom);
    }
  }
  await p.evaluate(() => (document.documentElement.style.zoom = ""));
  await p.setViewportSize({ width: 1440, height: 940 });
  await button(p, "Add user").press("Enter");
  await dialog.locator("[name=username]").fill("taylor");
  await save();
  await row("taylor").waitFor();
  await nav("Roles");
  await button(p, "Add role").click();
  await dialog.locator("[name=name]").fill("Observers");
  await dialog.locator("[name=access]").selectOption("read");
  await save();
  await row("Observers").waitFor();
  await nav("Users");
  await button(row("taylor"), "Assign access").click();
  await dialog.locator("[name=operator]").fill("observer");
  await dialog
    .locator("[name=role]")
    .selectOption({ label: "Observers · read" });
  await save();
  await row("taylor").getByText("Observers", { exact: true }).waitFor();
  await nav("Teams");
  await button(p, "Add team").click();
  await dialog.locator("[name=name]").fill("Operations");
  await dialog.locator("[name=members]").first().check();
  await save();
  await row("Operations").waitFor();
  await capture("teams");
  await nav("Sessions");
  await row("author").waitFor();
  await capture("sessions");
  await button(row("author"), "Revoke").click();
  await save();
  await button(a, "Refresh").click();
  await button(a, "Sign in").waitFor();
  await nav("Users");
  await button(row("reviewer"), "Suspend").click();
  await save();
  await button(row("reviewer"), "Reactivate").click();
  await save();
  await button(r, "Refresh").click();
  await button(r, "Sign in").waitFor();
  await nav("Security history");
  await row("User suspended").waitFor();
  await row("User reactivated").waitFor();
  await row("Session revoked").waitFor();
  await capture("history");
  for (const token of session.values())
    assert.ok(!(await p.locator("main").innerText()).includes(token));
  await nav("Organizations");
  await button(p, "Add organization").click();
  await dialog.locator("[name=name]").fill("Support");
  await dialog.locator("[name=workspace]").fill("support");
  await save();
  await row("Support").waitFor();
  await button(p, "End session").click();
  await button(p, "Sign in").waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.",
  );
} finally {
  lab.stdin.end("\n");
  await browser?.close();
  assert.equal((await done)[0], 0);
}
