import { strict as assert } from "node:assert";
import { execFileSync, spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { once } from "node:events";
import { chmod, mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
import { start } from "../serve.mjs";

const root = await mkdtemp(join(tmpdir(), "observe-"));
const python = process.env.PYTHON || "python3";
const run = (...args) =>
  execFileSync(python, ["enterprise.py", ...args], { encoding: "utf8", timeout: 10000 });
const server = await start(0);
let browser, child, closed;
try {
  browser = await chromium.launch({ channel: "chrome" });
  const page = await browser.newPage({ viewport: { width: 345, height: 740 } });
  page.setDefaultTimeout(6000);
  await page.goto("http://127.0.0.1:" + server.address().port);
  await page.locator("#observe-count").filter({ hasText: "1" }).waitFor();
  const id = await page.getAttribute("#maple-offers", "data-run-id");
  await page.click("#observe-toggle");
  const downloading = page.waitForEvent("download");
  await page.click("#observe-export");
  const input = join(root, "report.json");
  await (await downloading).saveAs(input);
  await chmod(input, 0o600);
  for (const tenant of ["north", "south"]) {
    await mkdir(join(root, tenant), { mode: 0o700 });
    const key = join(root, tenant, "desk.key");
    await writeFile(key, randomBytes(32), { mode: 0o600 });
    const batch = join(root, tenant + ".signed");
    run(
      "sign-web",
      "--tenant",
      tenant,
      "--producer",
      "desk",
      "--input",
      input,
      "--key",
      key,
      "--output",
      batch,
    );
    const collect = [
      "collect",
      "--root",
      root,
      "--tenant",
      tenant,
      "--producer",
      "desk",
      "--batch",
      batch,
    ];
    assert.equal(JSON.parse(run(...collect)).added, 4);
    assert.equal(JSON.parse(run(...collect)).added, 0);
  }
  // A second independent producer contributes synthetic metering at synthetic rates.
  execFileSync(python, [
    "-c",
    `import sys,secrets,time
from pathlib import Path
from maple.observe import Event, RateCard, usage, sign
folder=Path(sys.argv[1])/"north"
key=secrets.token_bytes(32)
now=int(time.time()*1000)-1000
from maple.observe import Ledger
south=Ledger(Path(sys.argv[1])/"south"/"events.db","south")
assert south.prune(now-12*3600000,confirm=True)==0
rows=[]
for i in range(6):
    current=i>=3
    event=Event("north","model","call"+str(i),"model-trace",now-(0 if current else 86400000),"model","ok","test",duration_ms=150 if current else 50,model="metered")
    rows.append(usage(event,10,5,rates=RateCard("fixture",1000,2000,0,0)))
for name,data in [("model.key",key),("usage",sign(rows,key))]:
    file=folder/name
    file.touch(mode=0o600)
    file.write_bytes(data)`,
    root,
  ]);
  run(
    "collect",
    "--root",
    root,
    "--tenant",
    "north",
    "--producer",
    "model",
    "--batch",
    join(root, "north", "usage"),
  );
  const sessions = join(root, "sessions");
  child = spawn(
    python,
    [
      "-u",
      "enterprise.py",
      "serve",
      "--root",
      root,
      "--tenant",
      "north",
      "--tenant",
      "south",
      "--session-dir",
      sessions,
      "--port",
      "0",
    ],
    { stdio: ["ignore", "pipe", "inherit"] },
  );
  closed = once(child, "close");
  const lines = createInterface({ input: child.stdout });
  const [url] = await Promise.race([
    once(lines, "line", { signal: AbortSignal.timeout(8000) }),
    closed.then(() => {
      throw Error("Console exited");
    }),
  ]);
  assert.match(url, /^http:\/\/127\.0\.0\.1:\d+\/$/);
  const origin = new URL(url).origin;
  const keys = await Promise.all(
    ["north", "south"].map(async (t) =>
      (await readFile(join(sessions, t + ".token"), "utf8")).trim(),
    ),
  );
  const errors = [];
  page.on("pageerror", () => errors.push("page error"));
  page.on("request", (request) => {
    if (
      new URL(request.url()).origin !== origin ||
      keys.some((key) => request.url().includes(key) || request.postData()?.includes(key))
    )
      errors.push("request scope");
  });
  await page.goto(url);
  const login = async (i) => {
    await page.fill("#token", keys[i]);
    await page.click("#open");
    await page.locator("#report").filter({ hasText: id }).waitFor();
    assert.equal(await page.inputValue("#token"), "");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  };
  await login(0);
  const model = page.locator("#group option").filter({ hasText: "metered" });
  await page.selectOption("#group", { label: await model.textContent() });
  assert.match(await page.innerText("#report"), /0\.000060000/);
  assert.match(await page.innerText("#report"), /regression|slower/i);
  await page.selectOption("#hours", "1");
  await page.locator("#report").filter({ hasText: id }).waitFor();
  assert.doesNotMatch(await page.innerText("#report"), /p95 regression/i);
  const requested = page.waitForRequest(origin + "/api/score");
  let release;
  const paused = new Promise((resolve) => {
    release = resolve;
  });
  await page.route(
    origin + "/api/score",
    async (route) => {
      const response = await route.fetch();
      await paused;
      await route.fulfill({ response });
    },
    { times: 1 },
  );
  await page.click("#refresh");
  await requested;
  await page.click("#close");
  release();
  assert.equal(await page.textContent("#report"), "");
  await page.reload();
  await page.fill("#token", keys[1]);
  await page.click("#open");
  await page
    .locator("#status")
    .filter({ hasText: /shorter window/i })
    .waitFor();
  assert.equal(await page.textContent("#report"), "");
  await page.selectOption("#hours", "1");
  await login(1);
  assert.doesNotMatch(await page.textContent("#report"), /metered|north|model-trace/);
  assert.deepEqual(
    await page.evaluate(() => [localStorage.length, sessionStorage.length]),
    [0, 0],
  );
  await page.route(
    origin + "/api/score",
    async (route) => {
      const response = await route.fetch();
      const data = await response.json();
      await route.fulfill({ response, json: { ...data, expires_in_ms: 100 } });
    },
    { times: 1 },
  );
  await page.click("#refresh");
  await page
    .locator("#status")
    .filter({ hasText: /expired/i })
    .waitFor();
  assert.equal(await page.textContent("#report"), "");
  assert.deepEqual(errors, []);
  console.log(
    "Enterprise Chrome passed: browser download, signing, two producers, replay, two tenant sessions, synthetic metering, regression alert, close and isolation.",
  );
} finally {
  if (child && child.exitCode === null) child.kill("SIGINT");
  if (closed) await closed;
  await browser?.close();
  server.close();
  await rm(root, { recursive: true, force: true });
}
