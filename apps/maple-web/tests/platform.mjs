import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { chromium } from "playwright";

const { tokens, port } = JSON.parse(readFileSync(0, "utf8"));
const origin = "http://127.0.0.1:" + port;
const browser = await chromium.launch({
  channel: "chrome",
  env: { ...process.env, MAPLE_PG_PASSWORD: "" },
});
try {
  const context = await browser.newContext();
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (req) => {
    if (new URL(req.url()).origin !== origin) errors.push("unexpected origin");
    if (Object.values(tokens).some((t) => req.url().includes(t) || req.postData()?.includes(t)))
      errors.push("session exposed");
  });
  await page.goto(origin);
  await page.evaluate(() => {
    IDBFactory.prototype.open = () => {
      throw new Error("Storage denied");
    };
  });
  await page.fill("#token", tokens.alpha);
  await page.click("#pair");
  await page
    .locator("#notice")
    .filter({ hasText: /failed/i })
    .waitFor();
  assert.ok(await page.isDisabled("#sync"));
  assert.ok(await page.isDisabled("#queue"));
  assert.ok(await page.isEnabled("#pair"));
  await page.reload();
  await page.fill("#values", "-3, 4, 7");
  await page.click("#calculate");
  await page.locator("#local").filter({ hasText: "8" }).waitFor();
  await page.fill("#token", tokens.alpha);
  await page.click("#pair");
  await page.locator("#identity").filter({ hasText: "alpha" }).waitFor();
  await context.setOffline(true);
  await page.click("#queue");
  await page.locator("#jobs").filter({ hasText: "Pending" }).waitFor();
  await page.click("#sync");
  await page
    .locator("#notice")
    .filter({ hasText: /failed|offline/i })
    .waitFor();
  await context.setOffline(false);
  const pair = async (token) => {
    await page.reload();
    await page.fill("#token", token);
    await page.click("#pair");
    await page
      .locator("#identity")
      .filter({ hasText: /north|south/ })
      .waitFor();
  };
  await page.click("#disconnect");
  await page.fill("#token", tokens.beta);
  await page.click("#pair");
  await page.locator("#identity").filter({ hasText: "beta" }).waitFor();
  assert.equal(await page.inputValue("#values"), "");
  assert.ok(!(await page.innerText("#local")).includes("Sum 8"));
  assert.equal(await page.locator("#jobs li").count(), 0);
  await pair(tokens.alpha);
  await page.locator("#jobs").filter({ hasText: "Pending" }).waitFor();
  let receipt;
  await page.route(
    origin + "/api/v1/submit",
    async (route) => {
      const response = await route.fetch();
      receipt = (await response.json()).receipt;
      await route.abort();
    },
    { times: 1 },
  );
  await page.click("#sync");
  await page
    .locator("#notice")
    .filter({ hasText: /failed|offline/i })
    .waitFor();
  assert.ok(receipt);
  await pair(tokens.alpha);
  await page.click("#sync");
  await page.locator("#jobs").filter({ hasText: receipt }).waitFor();
  const storage = await context.storageState({ indexedDB: true });
  assert.ok(!Object.values(tokens).some((t) => JSON.stringify(storage).includes(t)));
  await page.close();
  function worker(kind) {
    execFileSync(
      process.env.PYTHON || "python3",
      [
        "platform_cli.py",
        "worker",
        "--workspace",
        "north",
        "--agent-id",
        "trialagent",
        "--kind",
        kind,
      ],
      { timeout: 30000, stdio: "inherit" },
    );
  }
  worker("summary");
  const fresh = await context.newPage();
  await fresh.goto(origin);
  const results = await fresh.evaluate(
    async ({ tokens, receipt }) => {
      const { connect } = await import("/dist/sdk.js");
      const result = {};
      for (const [label, token] of Object.entries(tokens)) {
        const client = await connect(token);
        try {
          result[label] = await client.status("summary", receipt);
        } catch (error) {
          if (error.status !== 400) throw error;
          result[label] = "denied";
        }
      }
      return result;
    },
    { tokens, receipt },
  );
  const expected = { state: "succeeded", result: { sum: 8, min: -3, max: 7 } };
  assert.deepEqual(results, {
    alpha: expected,
    reader: expected,
    beta: "denied",
    peer: "denied",
    peer_reader: "denied",
    beta_reader: "denied",
  });
  const second = await fresh.evaluate(async (token) => {
    const { connect } = await import("/dist/sdk.js");
    const client = await connect(token);
    await client.enqueue({
      id: crypto.randomUUID(),
      kind: "compare",
      input: { budgetCents: 100, maxDays: 1, offers: [{ days: 1, cents: 80, approved: true }] },
    });
    await client.sync();
    return (await client.list()).find((entry) => entry.job.kind === "compare").receipt;
  }, tokens.alpha);
  worker("compare");
  assert.deepEqual(
    await fresh.evaluate(
      async ({ token, second }) => {
        const { connect } = await import("/dist/sdk.js");
        return (await connect(token)).status("compare", second);
      },
      { token: tokens.alpha, second },
    ),
    { state: "succeeded", result: { winner: 0 } },
  );
  assert.deepEqual(errors, []);
  console.log(
    "Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.",
  );
} finally {
  await browser.close();
}
