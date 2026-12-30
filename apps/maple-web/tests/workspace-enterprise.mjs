// Exercise real gateways. Never put bearer material in logs or captures.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { readFileSync } from "node:fs";
import { chromium } from "playwright";

const lab = spawn(process.env.PYTHON || "python", ["-m", "tests.workspace_enterprise_lab"],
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
    for (const width of [1440, 1280, 640, 360]) {
      await page.setViewportSize({width, height: 900});
      await page.evaluate(() => scrollTo(0,0));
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
  await page.evaluate(()=>document.documentElement.style.zoom="");
}

try {
  const [a,b] = JSON.parse((await lines[Symbol.asyncIterator]().next()).value);
  browser = await chromium.launch({channel:"chrome"});
  const red = a.tenants.red;
  const page = await open(a.url, red.alice);
  const reviewer = await open(b.url, b.tenants.red.robin);
  assert.equal(await reviewer.inputValue("#view"), "pending");
  assert.equal(await page.evaluate(async()=> (await import("/workspace-sdk.js")).VERSION),"1.0.0");
  assert.match(await page.textContent("#tools"), /document.search/);
  await page.fill("#question", "Can I return an order?");
  await page.press("#question","Enter");
  await page.waitForSelector("#submit");
  await page.fill("#question","How long?");
  await page.press("#question","Enter");
  await page.waitForSelector("#previous");
  assert.match(await page.inputValue("#draft"),/30 days/);
  await page.fill("#search","return an order");
  assert.equal(await page.locator("#threads button").count(),1);
  await page.fill("#search","");
  await page.selectOption("#specialist","evaluator");
  assert.equal(await page.locator("#steps tbody tr").count(),1);
  await page.selectOption("#specialist","");
  await inspect(page,"author");
  await page.press("#submit","Enter");
  await reviewer.waitForSelector("#approve");
  assert.ok(await reviewer.isHidden("#previous"));
  await reviewer.press("#approve","Enter");
  await page.waitForSelector("#archive");
  await page.click("#archive");
  await page.waitForFunction(()=>document.getElementById("archive").textContent==="Restore");
  await page.click("#archive");
  await page.waitForFunction(()=>document.getElementById("archive").textContent==="Archive");
  await page.click("#new");
  await page.fill("#question","Orion");
  await page.setInputFiles("#file",{name:"guide.txt",mimeType:"text/plain",
    buffer:Buffer.from("Orion orders ship on Tuesday.")});
  await page.click("#ask");
  await page.waitForSelector("#submit");
  assert.match(await page.inputValue("#draft"),/Tuesday/);
  await page.fill("#draft","Unsent revision");
  await page.route("**/state",route=>route.fulfill({status:503,body:"{}"}));
  await page.click("#refresh");
  await page.waitForSelector("#notice.error");
  assert.ok(await page.isDisabled("#submit"));
  await page.unroute("**/state");
  await page.click("#refresh");
  await page.waitForSelector("#submit:enabled");
  assert.equal(await page.inputValue("#draft"),"Unsent revision");
  await page.setInputFiles("#file",{name:"retained.txt",mimeType:"text/plain",
    buffer:Buffer.from("Sample text")});
  await page.click("#new");
  await page.click("#threads button:first-child");
  assert.equal(await page.evaluate(()=>document.querySelector("#file").files.length),1);
  await page.click("#new");
  const bob = await open(b.url,b.tenants.red.bob);
  await bob.fill("#question","How do I reset my password?");
  await bob.click("#ask");
  await page.waitForFunction(()=>document.querySelector("#threads button").textContent.includes("password"));
  await page.click("#threads button:first-child");
  assert.notEqual(await page.inputValue("#draft"),"Unsent revision");
  assert.match(await page.inputValue("#unsent"),/Unsent revision/);
  await page.click("#new");
  await page.route("**/work",async route=>{await route.fetch(); await route.abort();},{times:1});
  await page.fill("#question","Can I return my order?");
  await page.click("#ask");
  await page.waitForSelector("#notice.error");
  await page.click("#refresh");
  await page.waitForSelector("#submit:enabled");
  assert.equal(await page.locator("#threads button").count(),3);
  assert.equal(await page.inputValue("#question"),"");
  const reader=await open(red.studio.url,red.studio.key);
  const snapshot = reader.waitForResponse(r=>r.url().endsWith("/api/snapshot"));
  await reader.click("#refresh");
  assert.equal((await snapshot).status(),200);
  assert.ok(await reader.isHidden("#limits"));
  const admin=await open(red.budget.url,red.budget.key);
  const other=await open(b.tenants.red.budget.url,b.tenants.red.budget.key);
  await admin.fill("#tokens","40000");
  await admin.press("#tokens","Enter");
  await admin.waitForFunction(()=>document.querySelector("#policyRevision").textContent.includes("revision 2"));
  await other.click("#save");
  await other.waitForSelector("#notice.error");
  assert.ok(await other.isDisabled("#save"));
  await other.click("#refresh");
  await other.waitForSelector("#save:enabled");
  assert.equal(await other.inputValue("#tokens"),"40000");
  assert.doesNotMatch(await admin.textContent("body"),/Orion|Tuesday|How long/);
  await inspect(admin,"budget");
  await page.click("#logout");
  await page.waitForSelector("#key");
  assert.equal(await page.inputValue("#draft"),"");
  assert.equal(await page.textContent("#threads"),"");
  assert.equal(errors,0);
  console.log("Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.");
} finally {
  await browser?.close();
  lab.stdin.end();
  await exit;
}
