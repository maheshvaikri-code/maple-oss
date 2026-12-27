// Local PostgreSQL, Chrome and a disposable HTTPS issuer. No site credentials.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createHmac } from "node:crypto";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { setTimeout as delay } from "node:timers/promises";
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright";
import { fitWindow } from "./design-capture.mjs";

const shots = process.env.MAPLE_IDENTITY_SHOTS;
if (shots) await mkdir(shots, { recursive: true });
const lab = spawn(
  process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--identity-test"],
  {
    cwd: new URL("../../../", import.meta.url),
    stdio: ["pipe", "pipe", "inherit"],
  },
);
const done = once(lab, "exit");
const button = (p, name) => p.getByRole("button", { name, exact: true });
const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
async function totp(secret) {
  const remaining = 30000 - (Date.now() % 30000);
  if (remaining < 3000) await delay(remaining + 30);
  const bits = Array.from(secret, (c) =>
    alphabet.indexOf(c).toString(2).padStart(5, "0"),
  ).join("");
  const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const moving = Buffer.alloc(8);
  moving.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const digest = createHmac("sha1", key).update(moving).digest();
  return String(
    (digest.readUInt32BE(digest[19] & 15) & 0x7fffffff) % 1000000,
  ).padStart(6, "0");
}
let browser;
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    done.then(() => {
      throw Error("Identity lab stopped");
    }),
  ]);
  const { author, reviewer } = JSON.parse(line);
  browser = await chromium.launch({
    channel: "chrome",
    args: [
      "--disable-gpu",
      "--ignore-certificate-errors-spki-list=" + reviewer.pin,
    ],
  });
  const errors = [];
  async function open(config, mode) {
    const p = await browser.newPage({
      reducedMotion: "reduce",
      serviceWorkers: "block",
    });
    p.setDefaultTimeout(7000);
    if (mode === "oidc") await p.clock.install();
    p.on("pageerror", () => errors.push("page error"));
    p.on("request", (req) => {
      const url = new URL(req.url());
      if (![config.url, reviewer.provider].includes(url.origin))
        errors.push("outside lab");
      if (url.origin === reviewer.provider && req.headers().authorization)
        errors.push("bearer escaped");
      if (
        req.url().includes(author.password) ||
        req.url().includes(author.setup_key)
      )
        errors.push("secret in URL");
    });
    await p.goto(config.url);
    await button(
      p,
      mode === "local" ? "Sign in" : "Continue with single sign-on",
    ).waitFor();
    assert.equal(await p.getByLabel("Session key").isVisible(), false);
    for (const colorScheme of ["light", "dark"]) {
      await p.emulateMedia({ colorScheme });
      await p.waitForFunction(
        (c) => document.documentElement.dataset.theme === c,
        colorScheme,
      );
      for (const [width, zoom] of [
        [1440, 1],
        [1280, 1],
        [390, 1],
        [1280, 2],
      ]) {
        await p.setViewportSize({ width, height: 920 });
        await p.evaluate(
          (z) => (document.documentElement.style.zoom = z),
          zoom,
        );
        assert.ok(
          await p.evaluate(
            () =>
              document.documentElement.scrollWidth <=
                document.documentElement.clientWidth + 1 &&
              getComputedStyle(document.documentElement).backgroundColor ===
                getComputedStyle(document.body).backgroundColor &&
              !document.getAnimations().length,
          ),
        );
        if (shots) {
          await fitWindow(p);
          await p.screenshot({
            path:
              shots + "/" + [mode, colorScheme, width, zoom].join("-") + ".png",
          });
        }
      }
    }
    await p.evaluate(() => (document.documentElement.style.zoom = ""));
    return p;
  }
  const a = await open(author, "local");
  await a.getByLabel("Username").fill(author.username);
  await a.keyboard.press("Tab");
  await a.keyboard.type(author.password);
  await a.keyboard.press("Tab");
  await a.keyboard.type(await totp(author.setup_key));
  const signedIn = a.waitForResponse(
    (r) => r.url() === author.url + "/auth/login",
  );
  await a.keyboard.press("Enter");
  const response = await signedIn;
  assert.equal(response.status(), 200);
  const credential = (await response.json()).token;
  await button(a, "Access policy").click();
  await button(a, "Offboard mira").click();
  await button(a, "Review draft").click();
  await button(a, "Submit proposal").click();
  await a.getByText("Proposal submitted", { exact: true }).waitFor();
  const r = await open(reviewer, "oidc");
  await button(r, "Continue with single sign-on").press("Enter");
  await button(r, "Review inbox").click();
  assert.ok(r.url() === reviewer.url + "/");
  await button(r, "Inspect").first().click();
  await r.getByRole("dialog").getByText(/mira/).waitFor();
  await button(r, "Approve").click();
  await button(r, "Confirm approval").click();
  await r.getByText("Proposal approved", { exact: true }).waitFor();
  await button(a, "Access policy").click();
  await button(a, "Refresh").click();
  await a.getByText("Policy v2", { exact: true }).waitFor();
  assert.equal(await a.getByText("mira", { exact: true }).count(), 0);
  for (const p of [a, r]) {
    assert.equal(
      await p.evaluate(() => localStorage.length + sessionStorage.length),
      0,
    );
    assert.equal((await p.context().cookies()).length, 0);
  }
  await button(a, "End session").click();
  await button(a, "Sign in").waitFor();
  const denied = await a.request.post(author.url + "/api/snapshot", {
    headers: { Origin: author.url, Authorization: "Bearer " + credential },
    data: {},
  });
  assert.equal(denied.status(), 403);
  await button(r, "Inspect").first().click();
  await r.getByRole("dialog").waitFor();
  await r.route("**/auth/check", (route) =>
    route.fulfill({ status: 403, json: {} }),
  );
  await r.clock.fastForward(31000);
  await button(r, "Continue with single sign-on").waitFor({ timeout: 35000 });
  assert.equal(await r.getByRole("dialog").count(), 0);
  assert.deepEqual(errors, []);
  console.log(
    "Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.",
  );
} finally {
  lab.stdin.end("\n");
  await browser?.close();
  const [exit] = await done;
  assert.equal(exit, 0);
}
