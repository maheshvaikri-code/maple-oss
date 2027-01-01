import { studioPage } from "./studio-page.mjs";
// Private PostgreSQL and SQLite. No site credentials or public providers.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright";
import { fitWindow } from "./design-capture.mjs";
import { walkControl } from "./studio-control.mjs";
import { walkOperations } from "./studio-operations.mjs";
import { totp } from "./studio-totp.mjs";

const native = process.argv.includes("--native");
const shared = native || process.argv.includes("--shared");
const shots = process.env.MAPLE_DIRECTORY_SHOTS;
if (shots) await mkdir(shots, { recursive: true });
const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", native ? "--native" : shared ? "--shared" : "--directory"],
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
    args: [
      "--disable-gpu",
      ...(shared ? ["--ignore-certificate-errors-spki-list=" + profiles.reviewer.pin] : []),
    ],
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
      const origin = new URL(req.url()).origin;
      if (![config.url, config.provider].includes(origin)) errors.push("outside lab");
      if (origin === config.provider && req.headers().authorization)
        errors.push("bearer escaped");
    });
    await p.goto(config.url);
    if (config.provider) {
      await button(p, "Continue with single sign-on").press("Enter");
      await (await studioPage(p, "Human Approvals")).waitFor();
      return p;
    }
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
  if (native) {
    assert.equal(await button(p, "Capabilities").count(), 0);
    await (await studioPage(a, "Capabilities")).click();
    await a.getByRole("searchbox").fill("placement");
    await button(a, "Check Control Center").click();
    await a.getByRole("heading", { name: "Job scheduler", exact: true }).waitFor();
    await walkControl(a, r, shots);
    await walkOperations(a, shots);
  }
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
  const loginName = shared ? "ops  team" : "observer";
  await dialog.locator("[name=operator]").fill(loginName);
  await dialog
    .locator("[name=role]")
    .selectOption({ label: "Observers · read" });
  await save();
  if (shared) {
    await nav("Approvals");
    await p.getByText("Awaiting another administrator").waitFor();
    assert.equal(await button(p, "Approve").count(), 0);
    await capture("pending");
    const q = await open("approver");
    await button(q.locator("nav"), "Approvals").press("Enter");
    await q.getByText("admin:administrator", { exact: true }).waitFor();
    await button(q, "Approve").press("Enter");
    const confirm = q.getByRole("dialog");
    for (const container of [q.locator(".directory-request"), confirm]) {
      const login = container.getByText(loginName, { exact: true });
      assert.equal(await login.innerText(), loginName);
    }
    if (shots) await q.screenshot({ path: shots + "/confirm.png" });
    await q.evaluate(() => (document.documentElement.style.zoom = "2"));
    assert.ok(
      await confirm.evaluate((dialog) => {
        const box = dialog.getBoundingClientRect();
        return box.top >= -1 && box.bottom <= innerHeight + 1;
      }),
    );
    await button(confirm, "Approve request").press("Enter");
    await q.getByText("No pending requests.").waitFor();
    await button(p, "Refresh").click();
    await p.getByText("No pending requests.").waitFor();
    await nav("Users");
  }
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
  await button(r, shared ? "Continue with single sign-on" : "Sign in").waitFor();
  await nav("Security history");
  await row("User suspended").waitFor();
  await row("User reactivated").waitFor();
  await row("Session revoked").waitFor();
  await capture("history");
  for (const token of session.values())
    assert.ok(!(await p.locator("main").innerText()).includes(token));
  if (native) {
    const e = await open("responder");
    await e.getByText("Emergency access", { exact: true }).waitFor();
    for (const action of ["Approvals", "Roles", "Teams", "Add user", "Assign access", "Retire"])
      assert.equal(await button(e, action).count(), 0);
    for (const colorScheme of ["light", "dark"]) {
      await e.emulateMedia({ colorScheme });
      await e.waitForFunction((t) => document.documentElement.dataset.theme === t, colorScheme);
      for (const [width, zoom] of [[1440, 1], [1280, 1], [1280, 2], [390, 1]]) {
        await e.setViewportSize({width, height: 940});
        await e.evaluate((z) => (document.documentElement.style.zoom = z), zoom);
        assert.ok(await e.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
        if (shots) await fitWindow(e);
        if (shots) await e.screenshot({path: shots + "/emergency-" + colorScheme + "-" + width + "-" + zoom + ".png"});
      }
    }
    const target = e.locator(".directory-row").filter({ hasText: "taylor" });
    await button(target, "Suspend").press("Enter");
    await button(e.getByRole("dialog"), "Suspend user").press("Enter");
    await target.getByText("Suspended").waitFor();
    assert.equal(await button(target, "Reactivate").count(), 0);
    await button(p, "Refresh").click();
    await row("admin:responder").waitFor();
    console.log("Native emergency access passed with restricted controls and audited suspension.");
  }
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
    shared
      ? "Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation."
      : "Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.",
  );
} finally {
  lab.stdin.end("\n");
  await browser?.close();
  assert.equal((await done)[0], 0);
}
