// Exercise real gateways. Never put bearer material in logs or captures.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { readFileSync } from "node:fs";
import { chromium } from "playwright";

const lab = spawn(process.env.PYTHON || "python", ["-m", "tests.workspace_runtime_lab"],
  { stdio: ["pipe", "pipe", "inherit"] });
const exit = once(lab, "exit");
const lines = createInterface({input: lab.stdout});
let browser, errors = 0;
async function open(url, key) {
  const page = await browser.newPage({reducedMotion: "reduce", serviceWorkers: "block",
    viewport: {width: 1440, height: 900}, colorScheme: "light"});
  page.setDefaultTimeout(10000);
  page.on("pageerror", () => errors++);
  await page.route("**/*", route => {
    if (new URL(route.request().url()).origin === url) return route.continue();
    errors++;
    return route.abort();
  });
  await page.goto(url);
  await page.fill("#key", key);
  await page.press("#key", "Enter");
  await page.waitForSelector("#logout");
  return page;
}

async function inspect(page, label) {
  if (process.env.MAPLE_AXE_PATH) await page.evaluate(readFileSync(process.env.MAPLE_AXE_PATH,"utf8"));
  for (const theme of ["light", "dark"]) {
    if (theme === "dark") await page.click("#theme");
    const colors = await page.evaluate(()=>[
      getComputedStyle(document.documentElement).backgroundColor,
      getComputedStyle(document.querySelector("#desk")).backgroundColor,
      getComputedStyle(document.querySelector("#submit")).backgroundColor,
      getComputedStyle(document.querySelector("#submit")).color
    ]);
    assert.deepEqual(colors,[
      theme==="dark" ? "rgb(20, 20, 21)" : "rgb(248, 247, 242)",
      theme==="dark" ? "rgb(30, 30, 31)" : "rgb(255, 255, 255)",
      "rgb(255, 74, 38)", "rgb(20, 20, 21)"
    ]);
    assert.ok(await page.evaluate(()=>{
      const color=id=>getComputedStyle(document.getElementById(id)).color;
      return color("status")!==color("router") && color("activity")!==color("router");
    }), "Reserve success colors for completed work");
    for (const width of [1440, 1280, 640, 360]) {
      await page.setViewportSize({width, height: 900});
      await page.evaluate(async () => {
        scrollTo(0,0);
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      if (process.env.MAPLE_WORKSPACE_SHOTS) {
        await page.screenshot({path:process.env.MAPLE_WORKSPACE_SHOTS+"/"+label+theme+width+".png"});
      }
      if (process.env.MAPLE_AXE_PATH) {
        const violations = await page.evaluate(async () => (await axe.run(document, {
          runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]}
        })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)]));
        assert.deepEqual(violations, []);
      }
    }
  }
  await page.setViewportSize({width:1280,height:900});
  await page.evaluate(()=>document.documentElement.style.zoom="200%");
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  // Exercise both the platform font and wider fallback font metrics.
  for (const spacing of ["normal", "0.14em"]) {
    await page.locator("#stages").evaluate((el, value) => el.style.letterSpacing = value, spacing);
    for (const width of [1280,1440]) {
      await page.setViewportSize({width,height:900});
      if (process.env.MAPLE_WORKSPACE_SHOTS && spacing === "normal") {
        await page.screenshot({path:process.env.MAPLE_WORKSPACE_SHOTS+"/"+label+"zoom"+width+".png"});
      }
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      assert.ok(await page.evaluate(()=>Array.from(document.querySelectorAll("#stages li")).every(item=>{
        const range=document.createRange();
        range.selectNodeContents(item.firstChild);
        return range.getClientRects().length===1;
      })), "Each stage name fits on a single line at 200% zoom");
      assert.ok(await page.evaluate(() => Array.from(document.querySelectorAll("#stages li")).every(item =>
        item.scrollWidth <= item.clientWidth &&
        item.querySelector("strong").scrollWidth <= item.querySelector("strong").clientWidth
      )), "Each stage and status fits its own row at 200% zoom");
    }
  }
  await page.locator("#stages").evaluate(el => el.style.letterSpacing = "");
  await page.evaluate(()=>document.documentElement.style.zoom="");
}

try {
  const [a,b] = JSON.parse((await lines[Symbol.asyncIterator]().next()).value);
  browser = await chromium.launch({channel:"chrome"});
  const red = a.tenants.red;
  const page = await open(a.url, red.alice);
  const review = await open(b.url,b.tenants.red.robin);
  assert.ok(await page.isHidden("#file"));
  assert.ok(await review.isHidden("#runtime"));
  await page.fill("#question","Can I return my order?");
  await page.press("#question","Enter");
  await page.waitForSelector("#submit");
  assert.equal(await page.textContent("#evaluator"),"Complete");
  assert.match(await page.inputValue("#draft"),/30 days/);
  await page.click("#traceLabel");
  const events = await page.locator("#events li").allTextContents();
  assert.ok(events.length >= 9);
  for (const stage of ["router","researcher","evaluator"]) {
    assert.ok(events.includes(stage+" · Complete · attempt 1"));
  }
  await page.click("#traceLabel");
  await inspect(page,"runtime");
  await page.click("#submit");
  await review.waitForSelector("#approve");
  await review.press("#approve","Enter");
  await page.waitForSelector("#archive");
  assert.match(await page.textContent("#receipt"),/Local receipt/);

  const result = await page.evaluate(async key=>{
    const {Workspace,VERSION}=await import("/workspace-sdk.js");
    const client=new Workspace(key);
    const work={threadId:"sample",runId:"sdk",question:"tracking",document:""};
    const progress=[];
    const state=await client.stream(work,e=>progress.push(e));
    const again=await client.stream(work,()=>{throw Error("repeated dispatch");});
    const controller=new AbortController();
    controller.abort();
    let error;
    try { await client.stream(work,()=>{},controller.signal); } catch(e) { error=e.name; }
    client.close(false);
    return [VERSION,progress.map(e=>e.revision),state.items.length,again.items.length,error];
  },red.alice);
  assert.equal(result[0],"1.0.0");
  assert.deepEqual(result[1],Array.from({length:result[1].length},(_,i)=>i+1));
  assert.ok(result[1].length>=9);
  assert.deepEqual(result.slice(2),[2,2,"AbortError"]);

  for (const frame of ['data: {"type":"progress","stage":"router","attempt":1,"revision":1,"kind":"claimed"}\n\n',
    'data: {"type":"progress","stage":"router","attempt":1,"revision":4,"kind":"claimed"}\n\n',
    'data: {"type":"complete"}\n\ndata: {"type":"complete"}\n\n']) {
    await page.route("**/work-stream",route=>route.fulfill({contentType:"text/event-stream",body:frame}),{times:1});
    assert.ok(await page.evaluate(async key=>{
      const {Workspace}=await import("/workspace-sdk.js");
      try { await new Workspace(key).stream({},()=>{}); } catch { return true; }
      return false;
    },red.alice));
  }
  // Simulate an older peer snapshot while the run has already committed.
  await page.click("#new");
  await page.route("**/state",async route=>{
    const response=await route.fetch();
    const snapshot=await response.json();
    snapshot.runtime.pending={threadId:"sample",runId:"sdk",question:"tracking",document:""};
    await route.fulfill({response,json:snapshot});
  });
  await page.waitForSelector("#resume:enabled");
  assert.ok(await page.isDisabled("#ask"),"poll must disable new turns while pending");
  await page.unroute("**/state");
  await page.click("#resume");
  await page.waitForSelector("#submit:enabled");
  assert.equal(await page.textContent("#router"),"Complete");
  assert.equal(await page.textContent("#evaluator"),"Complete");
  await page.click("#logout");
  assert.equal(await page.locator("#events li").count(),0);
  await page.reload();
  await page.waitForSelector("#login");
  assert.equal(await page.getAttribute("#theme","aria-pressed"),"true");
  assert.equal(await page.evaluate(()=>getComputedStyle(document.documentElement).backgroundColor),"rgb(20, 20, 21)");
  await page.click("#theme");
  await page.reload();
  await page.waitForSelector("#login");
  assert.equal(await page.getAttribute("#theme","aria-pressed"),"false");
  assert.equal(errors,0);
  console.log("Runtime passed: three streamed worker stages, exact review, SDK 1.0.0, replay, abort, truncated and invalid frames, themes, zoom and logout.");
} finally {
  await browser?.close();
  lab.stdin.end();
  await exit;
}
