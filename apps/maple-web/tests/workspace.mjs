// Exercise the private launcher without writing credentials to files or logs.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const child = spawn(process.env.PYTHON || "python", ["-m", "tools.workspace"]);
const exit = once(child, "exit");
const lines = createInterface({ input: child.stdout });
let browser, stage = "launch";
let external = 0, errors = 0, approvals = 0;
const capture = async (page, name) => {
  if (process.env.MAPLE_WORKSPACE_SHOTS) {
    const path = process.env.MAPLE_WORKSPACE_SHOTS + "/" + name;
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path + ".png" });
    if (await page.evaluate(() => document.documentElement.scrollHeight > innerHeight)) {
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      await page.screenshot({ path: path + "-bottom.png" });
      await page.evaluate(() => window.scrollTo(0, 0));
    }
  }
};
const fit = async (page) => {
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
};
const state = (page, label) => page.locator("#status").filter({ hasText: label }).waitFor();
const watchdog = setTimeout(() => {
  child.kill();
  console.error("Workspace timeout at " + stage);
  process.exit(1);
}, 60000);
try {
  const keys = JSON.parse((await lines[Symbol.asyncIterator]().next()).value);
  assert.match(keys.url, /^http:\/\/127\.0\.0\.1:\d+$/);
  browser = await chromium.launch({ channel: "chrome" });
  async function login(role, width) {
    const context = await browser.newContext({
      reducedMotion: "reduce", serviceWorkers: "block", viewport: {width, height: 900}
    });
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    page.on("pageerror", () => errors++);
    await context.route("**/*", route => {
      if (new URL(route.request().url()).origin === keys.url) return route.continue();
      external++;
      return route.abort();
    });
    await page.goto(keys.url);
    await fit(page);
    if (role === "author") {
      await capture(page,"signin");
      await page.fill("#key","wrong");
      await page.press("#key","Enter");
      await page.locator("#loginNote").filter({hasText:/Key not recognized/}).waitFor();
    }
    await page.fill("#key",keys[role]);
    await page.press("#key","Enter");
    await page.waitForSelector("#desk");
    return page;
  }
  stage = "sign-in";
  const a = await login("author",1440);
  const r = await login("reviewer",1280);
  await r.waitForSelector("#emptyReview");
  await capture(a,"compose");
  stage = "draft";
  await a.fill("#question","How do I reset my password?");
  await a.press("#question","Enter");
  await state(a,"Draft");
  assert.match(await a.inputValue("#draft"),/password/i);
  assert.match(await a.textContent("#source"),/Sign-in recovery/);
  await fit(a);
  await capture(a,"draft");
  await a.click("#theme");
  await capture(a,"alternate");
  for (const width of [640,360,1440]) {
    await a.setViewportSize({width,height:820});
    await fit(a);
    if (width===360) {
      await a.setViewportSize({width,height:1000});
      await a.locator("#submit").scrollIntoViewIfNeeded();
      await fit(a);
      await capture(a,"mobile");
    }
  }
  stage = "unavailable state";
  await a.route("**/state", route => route.fulfill({status:503}), {times:1});
  await a.click("#refresh");
  await a.locator("#notice").filter({hasText:/Refresh before continuing/}).waitFor();
  assert.ok(await a.isDisabled("#submit"));
  await a.click("#refresh");
  await a.waitForFunction(()=>!document.querySelector("#submit").disabled);
  stage = "competing authors";
  const other = await login("author",1280);
  const alternate = "My unsent answer from a second tab.";
  await other.fill("#draft", alternate);
  stage = "review";
  await a.fill("#draft","Review <img src=x> literally.");
  await a.click("#submit");
  await state(a,"Pending");
  await other.click("#submit");
  await state(other,"Pending");
  assert.equal(await other.inputValue("#draft"),"Review <img src=x> literally.");
  assert.equal(await other.inputValue("#unsent"),alternate);
  assert.ok(await other.isVisible("#unsent"));
  await r.click("#refresh");
  await state(r,"Pending");
  assert.equal(await r.inputValue("#draft"),"Review <img src=x> literally.");
  assert.ok(await r.isDisabled("#draft") || await r.locator("#draft").evaluate(el=>el.readOnly));
  await r.click("#reject");
  await state(r,"Rejected");
  await other.click("#refresh");
  await state(other,"Rejected");
  assert.equal(await other.inputValue("#unsent"),alternate);
  assert.equal(await other.inputValue("#draft"),"Review <img src=x> literally.");
  await other.click("#logout");
  assert.equal(await other.inputValue("#unsent"),"");
  await other.context().close();
  await a.click("#refresh");
  await state(a,"Rejected");
  const revision = "Select Forgot password to receive the reset link.";
  await a.fill("#draft",revision);
  await a.click("#submit");
  await state(a,"Pending");
  await r.click("#refresh");
  await state(r,"Pending");
  assert.equal(await r.inputValue("#draft"),revision);
  await capture(r,"review");
  stage = "lost response";
  await r.route("**/decision",async route=>{
    approvals++;
    const response=await route.fetch();
    assert.equal(response.status(),200);
    await route.abort();
  });
  await r.click("#approve");
  await r.waitForFunction(()=>!document.querySelector("#refresh").disabled && document.querySelector("#notice").textContent.length>0);
  await r.click("#refresh");
  await state(r,"Completed");
  assert.equal(approvals,1);
  const receipt=await r.textContent("#receipt");
  assert.ok(receipt.trim());
  await a.reload();
  await a.fill("#key",keys.author);
  await a.click("#login");
  await state(a,"Completed");
  assert.equal(await a.textContent("#receipt"),receipt);
  stage = "miss";
  await a.click("#new");
  await a.fill("#question","Which moons orbit Neptune?");
  await a.click("#ask");
  await a.waitForSelector("#miss");
  assert.ok(!await a.isVisible("#submit"));
  stage = "truncated reply";
  await a.click("#new");
  let runs = 0;
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  await a.route("**/turn",async route=>{
    runs++;
    const response = await route.fetch();
    const text = await response.text();
    await pending;
    await route.fulfill({response, body:text.slice(0,text.lastIndexOf("data:"))});
  });
  await a.fill("#question","How can I track my order?");
  await a.press("#question","Enter");
  await a.locator("#notice").filter({hasText:/Searching/}).waitFor();
  assert.ok(await a.isDisabled("#ask"));
  release();
  await a.locator("#notice").filter({hasText:/Response interrupted/}).waitFor();
  await state(a,"Draft");
  assert.equal(runs,1);
  assert.match(await a.textContent("#source"),/Order tracking/);
  await a.unroute("**/turn");
  stage = "follow-up";
  await a.fill("#draft","Keep this wording private.");
  await a.fill("#followup","Can I return it?");
  await a.press("#followup","Enter");
  await a.locator("#source").filter({hasText:"Returns policy"}).waitFor();
  assert.match(await a.textContent("#history"),/track my order/);
  assert.equal(await a.inputValue("#unsent"),"Keep this wording private.");
  await a.locator("#metrics").filter({hasText:/[1-9]\d* lookups/}).waitFor();
  await fit(a);
  await capture(a,"conversation");
  await a.click("#theme");
  await a.setViewportSize({width:360,height:820});
  await fit(a);
  await capture(a,"conversation-small");
  await a.fill("#followup","How do I reset my password?");
  await a.click("#continue");
  await a.locator("#source").filter({hasText:"Sign-in recovery"}).waitFor();
  assert.match(await a.textContent("#history"),/Can I return it/);
  await a.click("#submit");
  await state(a,"Pending");
  assert.ok(!await a.isVisible("#continue"));
  await r.click("#refresh");
  await state(r,"Pending");
  assert.ok(!await r.isVisible("#history"));
  assert.ok(!(await r.textContent("body")).includes("Keep this wording private."));
  stage = "sign-out";
  for (const page of [a,r]) {
    await page.click("#logout");
    await page.waitForSelector("#key");
    assert.equal(await page.inputValue("#key"),"");
    const local = await page.evaluate(()=>JSON.stringify([sessionStorage,localStorage,document.cookie,document.body.textContent]));
    assert.ok(![keys.author,keys.reviewer,revision].some(s=>local.includes(s)));
  }
  assert.equal(external+errors,0);
  console.log("Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, follow-ups, history, metrics, logout.");
} catch {
  console.error("Workspace verification failed at " + stage);
  process.exitCode = 1;
} finally {
  await browser?.close();
  lines.close();
  child.stdin.end("\n");
  const [code] = await exit;
  clearTimeout(watchdog);
  if(code!==0) process.exitCode=1;
}
