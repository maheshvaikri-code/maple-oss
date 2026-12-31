import { studioPage } from "./studio-page.mjs";
// One disposable lab. Never print launch data, Playwright call logs or key values.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { once } from "node:events";
import { lstat, mkdtemp, readFile, readdir, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const cases = [
  { version: "1.0", action: "withdraw", role: "author", state: "withdrawn" },
  { version: "2.0", action: "reject", role: "reviewer", state: "rejected" },
  { version: "3.0", action: "approve", role: "reviewer", state: "approved" },
];
let stage = "startup";
let violations = 0;
const writes = [];

async function session(browser, role, [url, token]) {
  stage = role + " context";
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/);
  const context = await browser.newContext({ reducedMotion: "reduce", serviceWorkers: "block" });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.on("pageerror", () => violations++);
  const endpoint = url + "/api/submissions";
  context.on("request", request => {
    if (new URL(request.url()).origin !== url) violations++;
    if (request.url() === endpoint) {
      const { op, sha256 } = request.postDataJSON();
      if (op && op !== "inspect") writes.push([role, op, sha256]);
    }
  });
  await context.route("**/*", route =>
    new URL(route.request().url()).origin === url ? route.continue() : route.abort());
  await context.routeWebSocket("**/*", socket => {
    violations++;
    return socket.close();
  });
  const button = name => page.getByRole("button", { name, exact: true });
  stage = role + " sign-in form";
  await page.goto(url);
  const key = page.getByLabel("Session key");
  await key.fill(token);
  stage = role + " initial snapshot";
  const [snapshot] = await Promise.all([
    page.waitForResponse(url + "/api/snapshot"),
    key.press("Enter"),
  ]);
  assert.equal(snapshot.status(), 200);
  stage = role + " workbench";
  await (await studioPage(page, "Workbench")).press("Enter");
  await button("Submissions").waitFor();
  const rows = async () => {
    const response = await page.request.post(endpoint, {
      headers: { Origin: url, Authorization: "Bearer " + token }, data: {}, maxRedirects: 0,
    });
    assert.equal(response.status(), 200);
    return (await response.json()).items;
  };
  return { page, button, rows, endpoint };
}

async function submit({ page, button }, version) {
  await button("Builder").click();
  await button("Validate workflow").press("Enter");
  await button("Prepare for review").click();
  await page.getByLabel("Release version").fill(version);
  await button("Prepare proposal").click();
  const digest = page.getByRole("dialog").getByText(/^[a-f0-9]{64}$/);
  await digest.waitFor();
  const sha256 = await digest.innerText();
  await button("Submit to lab").click();
  await page.getByText("Submitted for independent review.", { exact: true }).waitFor();
  await page.keyboard.press("Escape");
  await button("Submissions").click();
  return sha256;
}

async function inspect({ page, button }, { version, sha256 }, state) {
  await button("Inspect ticket " + version).press("Enter");
  await page.getByText(sha256, { exact: true }).waitFor();
  await page.getByText(new RegExp("^" + state + "$", "i")).first().waitFor();
}

async function decide({ page, button, endpoint }, item, key) {
  const review = page.getByLabel("Review key");
  const approve = button("Approve proposal");
  const reject = button("Reject proposal");
  if (item.role === "author") {
    await button("Withdraw proposal").press("Enter");
  } else {
    await review.fill(key);
    if (item.action === "reject") {
      await reject.press("Enter");
    } else {
      // Consume the real response privately. The browser must recover by reading.
      let recorded = false;
      await page.route(endpoint, async route => {
        const { op, sha256 } = route.request().postDataJSON();
        try {
          assert.equal(op, "approve");
          assert.equal(sha256, item.sha256);
          const response = await route.fetch({ maxRedirects: 0, maxRetries: 0 });
          recorded = response.status() === 200 && (await response.json()).recorded === true;
        } catch {
          violations++;
        }
        await route.abort();
      }, { times: 1 });
      await approve.press("Enter");
      await page.getByText(/Decision unconfirmed/).waitFor();
      assert.ok(recorded);
      assert.equal(await review.inputValue(), "");
      for (const control of [approve, reject, review]) assert.ok(await control.isDisabled());
      await button("Back to queue").press("Enter");
      await inspect({ page, button }, item, "approved");
    }
  }
  await page.getByText(new RegExp("^" + item.state + "$", "i")).first().waitFor();
  await page.getByText(item.sha256, { exact: true }).waitFor();
  await page.getByText(item.action === "approve" ? /classify → review/ : /No completed run/).waitFor();
  assert.equal(await page.getByRole("button", { name: /^(Approve|Reject|Withdraw) proposal$/ }).count(), 0);
  await button("Back to queue").click();
}

async function verifyReceipts(directory, rows) {
  const scope = createHash("sha256").update(JSON.stringify(["northstar", "procurement"])).digest("hex");
  assert.equal((await lstat(directory)).mode & 0o777, 0o700);
  const files = await readdir(directory);
  assert.equal(files.length, cases.length);
  const seen = new Set();
  for (const file of files) {
    const path = join(directory, file);
    const info = await lstat(path);
    assert.ok(info.isFile() && info.nlink === 1 && info.uid === process.geteuid());
    assert.equal(info.mode & 0o777, 0o600);
    const receipt = JSON.parse(await readFile(path, "utf8"));
    const { action, role, sha256 } = cases.find(item => item.sha256 === receipt.sha256);
    const { policy, decided } = rows.find(row => row.sha256 === sha256);
    assert.ok(Number.isFinite(Date.parse(decided)));
    assert.deepEqual(receipt, { schema: "maple.studio.receipt/1", scope, action, role, sha256, policy, decided });
    seen.add(sha256);
  }
  assert.equal(seen.size, cases.length);
}

async function journey(browser, endpoints, directory) {
  const author = await session(browser, "author", endpoints.author);
  const reviewer = await session(browser, "reviewer", endpoints.reviewer);
  await reviewer.button("Submissions").click();
  const expected = [];
  for (const item of cases) {
    stage = "prepare " + item.version;
    item.sha256 = await submit(author, item.version);
    expected.push(["author", "submit", item.sha256]);
    await reviewer.button("Refresh queue").click();
    stage = "handoff " + item.version;
    const decider = item.role === "author" ? author : reviewer;
    for (const actor of [author, reviewer]) {
      await inspect(actor, item, "pending");
      assert.equal(await actor.button("Withdraw proposal").count(), Number(actor === author));
      for (const name of ["Approve proposal", "Reject proposal"])
        assert.equal(await actor.button(name).count(), Number(actor === reviewer));
      assert.equal(await actor.page.getByLabel("Review key").count(), Number(actor === reviewer));
      if (actor !== decider) await actor.button("Back to queue").click();
    }
    stage = item.action;
    await decide(decider, item, endpoints.approvalKey);
    expected.push([item.role, item.action, item.sha256]);
    assert.deepEqual(writes, expected);
  }
  stage = "reconciliation";
  const rows = await reviewer.rows();
  assert.equal(rows.length, cases.length);
  assert.deepEqual(await author.rows(), rows);
  for (const { version, sha256, state } of cases) {
    const row = rows.find(entry => entry.version === version);
    assert.equal(row.name, "ticket");
    assert.equal(row.sha256, sha256);
    assert.equal(row.state, state);
    const executed = state === "approved";
    assert.equal(row.execution, executed ? "completed" : "none");
    assert.deepEqual(row.nodes, executed ? ["classify", "review"] : undefined);
    if (executed) assert.match(row.run, /\S/);
    else assert.equal(row.run, undefined);
  }
  await verifyReceipts(directory, rows);
  await reviewer.button("Inspect ticket 3.0").waitFor();
  assert.equal(violations, 0);
  if (process.argv.includes("--ui")) {
    stage = "interface";
    await (await import("./studio-pilot-ui.mjs")).verifyUI(reviewer.page, rows);
  }
  stage = "isolation";
  for (const { page } of [author, reviewer]) {
    assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 0);
    assert.deepEqual(await page.context().storageState({ indexedDB: true }), { cookies: [], origins: [] });
  }
  assert.equal(violations, 0);
  assert.deepEqual(writes, expected);
}

async function run(directory) {
  const lab = spawn(process.env.PYTHON || "python",
    ["-m", "tests.studio_lab", "--submissions", "--review-receipts", directory],
    { cwd: new URL("../../../", import.meta.url), stdio: ["pipe", "pipe", "ignore"] });
  const finished = once(lab, "exit");
  try {
    const [line] = await Promise.race([
      once(createInterface({ input: lab.stdout }), "line"),
      finished.then(() => { throw Error("Lab unavailable"); }),
    ]);
    stage = "browser launch";
    const browser = await chromium.launch({ channel: "chrome" });
    try {
      await journey(browser, JSON.parse(line), directory);
    } finally {
      await browser.close();
    }
  } finally {
    lab.stdin.end("\n");
    assert.equal((await finished)[0], 0);
  }
}

try {
  const directory = await mkdtemp(join(tmpdir(), "maple-pilot-"));
  try {
    await run(directory);
  } finally {
    await rm(directory, { recursive: true, force: true });
  }
  console.log("Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.");
} catch {
  console.error("Studio pilot failed during " + stage + ".");
  process.exitCode = 1;
}
