import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const python = process.env.PYTHON || "python3";
const workspace = process.env.MAPLE_WEB_WORKSPACE;
const ollama = process.env.MAPLE_TEST_OLLAMA === "1";
if (workspace) assert.ok(process.env.MAPLE_WEB_WORKER, "Set MAPLE_WEB_WORKER");
const dir = await mkdtemp(join(tmpdir(), "maple-browser-"));
const pair = join(dir, "token");
const args = ["-u", "pilot.py", "serve", "--port", "0", "--pair-file", pair];
if (workspace) args.push("--workspace", workspace);
if (ollama) args.push("--ollama");
const server = spawn(python, args, { stdio: ["ignore", "pipe", "inherit"] });
const closed = once(server, "close");
const lines = createInterface({ input: server.stdout });
let browser;
try {
  const [url] = await Promise.race([
    once(lines, "line", { signal: AbortSignal.timeout(15000) }),
    closed.then(([code]) => {
      throw new Error("Pilot exited early, code " + code);
    }),
  ]);
  assert.ok(/^http:\/\/127\.0\.0\.1:\d+\/$/.test(url));
  const token = (await readFile(pair, "utf8")).trim();
  assert.ok(/^[0-9a-f]{64}$/.test(token));
  browser = await chromium.launch({ channel: "chrome", headless: true });
  const calls = [];
  const errors = [];
  async function open() {
    const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
    page.setDefaultTimeout(10000);
    page.on("pageerror", () => errors.push("page error"));
    page.on("console", (msg) => {
      if (msg.text().includes(token)) errors.push("token logged");
    });
    page.on("request", (req) => {
      if (!req.url().startsWith(url)) errors.push("external request");
      if (req.url().includes(token) || req.postData()?.includes(token))
        errors.push("token in URL or body");
      if (["fetch", "xhr"].includes(req.resourceType())) calls.push(req.url());
    });
    await page.goto(url);
    await page.locator("#winner").filter({ hasText: "Northstar Supply" }).waitFor();
    assert.equal(await page.locator("#maple-offers").textContent(), "");
    assert.equal(await page.locator("#maple-offers").getAttribute("data-run-id"), null);
    assert.equal(await page.locator("#maple-offers").getAttribute("data-winner"), null);
    const bot = (key) => page.locator('[data-bot="' + key + '"]');
    await bot("toggle").click();
    assert.equal(await bot("token").inputValue(), "");
    assert.equal(await bot("token").getAttribute("type"), "password");
    assert.equal(await bot("token").getAttribute("autocomplete"), "off");
    async function post(button, action, status = 200) {
      const [response] = await Promise.all([
        page.waitForResponse(url + "api/" + action, { timeout: 65000 }),
        bot(button).click(),
      ]);
      assert.equal(response.status(), status);
      assert.equal(response.request().method(), "POST");
      await bot("cancel").waitFor({ state: "hidden" });
      return response;
    }
    return { page, bot, post };
  }

  const { page, bot, post } = await open();
  await bot("question").fill("How does budget work?");
  await bot("ask").click();
  assert.match(await bot("answer").innerText(), /at or below your budget/i);
  assert.deepEqual(calls, []);

  await bot("route").selectOption("bot");
  await bot("question").fill("returns policy");
  await bot("token").fill("0".repeat(64));
  await post("ask", "ask", 401);
  assert.match(await bot("answer").innerText(), /request failed/i);
  await bot("token").fill(token);
  const reply = await post("ask", "ask");
  assert.deepEqual(reply.request().postDataJSON(), {
    route: "bot",
    question: "returns policy",
  });
  assert.match(await bot("answer").innerText(), /within 30 days/i);

  await bot("route").selectOption("model");
  await bot("question").fill("What is a delivery deadline? Answer in one sentence.");
  const model = await post("ask", "ask", ollama ? 200 : 503);
  assert.equal(model.request().postDataJSON().route, "model");
  const answer = await bot("answer").innerText();
  if (ollama) {
    assert.ok(answer.trim());
    assert.equal(answer, (await model.json()).answer.trim());
  } else assert.match(answer, /request failed/i);
  assert.deepEqual(calls, Array(3).fill(url + "api/ask"));
  assert.ok(!(await page.content()).includes(token));
  assert.ok(
    !JSON.stringify(await page.context().storageState({ indexedDB: true })).includes(token),
  );
  assert.ok(
    !(await page.evaluate((value) => JSON.stringify(sessionStorage).includes(value), token)),
  );
  console.log(
    "Chrome passed: local guide, rejected token, Python Bot, token privacy and " +
      (ollama ? "local Qwen." : "disabled model without fallback."),
  );

  if (workspace) {
    await bot("confirm").check();
    await bot("close").click();
    await page.fill("#name0", "PrivateSupplier");
    await page.fill("#maxDays", "12");
    await page.click("#run");
    await page.locator("#winner").filter({ hasText: "Apex Industrial" }).waitFor();
    await bot("toggle").click();
    assert.ok(!(await bot("confirm").isChecked()));
    assert.ok(await bot("submit").isDisabled());
    assert.equal(calls.length, 3);
    await bot("confirm").check();
    const first = await post("submit", "submit");
    const body = first.request().postDataJSON();
    assert.deepEqual(Object.keys(body).sort(), ["id", "request"]);
    assert.deepEqual(body.request, {
      budgetCents: 500000,
      maxDays: 12,
      offers: [
        { cents: 425000, days: 5, approved: true },
        { cents: 395000, days: 9, approved: true },
        { cents: 510000, days: 3, approved: false },
      ],
    });
    const receipt = await bot("receipt").inputValue();
    assert.ok(receipt);
    assert.equal(receipt, (await first.json()).receipt);
    assert.ok(await bot("submit").isDisabled());
    await bot("confirm").check();
    const duplicate = await post("submit", "submit");
    assert.deepEqual(duplicate.request().postDataJSON(), body);
    assert.equal((await duplicate.json()).receipt, receipt);
    await post("status", "status");
    assert.match(await bot("result").innerText(), /^queued/);
    await page.close();

    execFileSync(
      python,
      ["pilot.py", "worker", "--workspace", workspace, "--agent-id", "webtester"],
      {
        env: { ...process.env, MAPLE_PG_USER: process.env.MAPLE_WEB_WORKER },
        stdio: "inherit",
        timeout: 30000,
      },
    );
    const fresh = await open();
    assert.equal(await fresh.bot("receipt").inputValue(), "");
    await fresh.bot("token").fill(token);
    await fresh.bot("receipt").fill(receipt);
    const status = await fresh.post("status", "status");
    assert.deepEqual(status.request().postDataJSON(), { receipt });
    assert.match(
      await fresh.bot("result").innerText(),
      /^succeeded · Offer 2 \(index 1\) · Advisory only/,
    );
    console.log(
      "Chrome passed: renewed consent, anonymous replay, queued receipt and fresh-client worker recovery.",
    );
  }
  const last = await open();
  await last.bot("token").fill(token);
  await last.bot("route").selectOption("bot");
  await last.bot("question").fill("ignored");
  let release;
  const gate = new Promise((resolve) => {
    release = resolve;
  });
  const endpoint = url + "api/ask";
  await last.page.route(
    endpoint,
    async (route) => {
      await gate;
      await route.fulfill({ json: { answer: "stale" } });
    },
    { times: 1 },
  );
  await Promise.all([last.page.waitForRequest(endpoint), last.bot("ask").click()]);
  await last.bot("cancel").click();
  assert.match(await last.bot("answer").innerText(), /Stopped waiting/);
  release();
  const markup = "<b>untrusted</b>";
  await last.page.route(endpoint, (route) => route.fulfill({ json: { answer: markup } }));
  await last.post("ask", "ask");
  assert.equal(await last.bot("answer").innerText(), markup);
  assert.equal(await last.bot("answer").locator("b").count(), 0);
  await last.page.route(url + "api/submit", (route) =>
    route.fulfill({ json: { receipt: "bad" } }),
  );
  await last.bot("confirm").check();
  await last.post("submit", "submit");
  assert.equal(await last.bot("receipt").inputValue(), "");
  await last.bot("receipt").fill("d1f0cf1c-a7ce-49c3-b63c-efc40130cd87");
  for (const status of ["queued", "invented"]) {
    await last.page.route(
      url + "api/status",
      (route) => route.fulfill({ json: { status, winner: 1 } }),
      { times: 1 },
    );
    await last.post("status", "status");
    assert.match(await last.bot("result").innerText(), /Request failed/);
  }
  assert.deepEqual(errors, []);
} finally {
  server.kill("SIGTERM");
  await browser?.close();
  await closed;
  await rm(dir, { recursive: true, force: true });
}
