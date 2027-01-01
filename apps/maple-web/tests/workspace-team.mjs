// Two real processes and a disposable cluster. Keep all keys in memory.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {createInterface} from "node:readline";
import {chromium} from "playwright";

const lab = spawn(process.env.PYTHON || "python", ["-m", "tests.workspace_team_lab"],
  {stdio:["pipe","pipe","inherit"]});
const exit = once(lab,"exit");
const lines = createInterface({input:lab.stdout});
let browser, stage = "launch", failures = 0;
const timer = setTimeout(()=>{
  lab.stdin.end();
  console.error("Team timeout at " + stage);
  process.exitCode = 1;
},90000);
async function capture(page, name) {
  assert.ok(await page.evaluate(()=> document.documentElement.scrollWidth <= innerWidth));
  if (process.env.MAPLE_WORKSPACE_SHOTS) {
    await page.screenshot({path:process.env.MAPLE_WORKSPACE_SHOTS+"/"+name+".png"});
  }
}
async function login(url,key,width) {
  const page=await browser.newPage({viewport:{width,height:900}, reducedMotion:"reduce",serviceWorkers:"block"});
  page.setDefaultTimeout(9500);
  page.on("pageerror",()=>failures++);
  await page.route("**/*",route=>{
    if(new URL(route.request().url()).origin === url) return route.continue();
    failures++;
    return route.abort();
  });
  await page.goto(url);
  await page.fill("#key", key);
  await page.press("#key","Enter");
  await page.waitForSelector("#logout");
  return page;
}
const status=(page,label)=>page.locator("#status").filter({hasText:label}).waitFor();
try {
  const [a,b]=JSON.parse((await lines[Symbol.asyncIterator]().next()).value);
  browser=await chromium.launch({channel:"chrome"});
  stage="team login";
  const alice=await login(a.url,a.tenants.red.alice,1440);
  const robin=await login(b.url,b.tenants.red.robin,1280);
  assert.match(await alice.textContent("#role"),/alice.*red/);
  await robin.waitForSelector("#emptyReview");
  stage="concurrent edit";
  await alice.fill("#question","Can I return this order?");
  await alice.press("#question","Enter");
  await status(alice,"Draft");
  const bob=await login(b.url,b.tenants.red.bob,1280);
  await bob.fill("#draft","Bob unsent alternative");
  await alice.fill("#draft","Alice proposed wording");
  await alice.click("#submit");
  await status(alice,"Pending");
  await bob.locator("#sync").filter({hasText:/Refresh/}).waitFor();
  assert.ok(await bob.isDisabled("#submit"));
  assert.equal(await bob.inputValue("#draft"),"Bob unsent alternative");
  await bob.click("#refresh");
  await status(bob,"Pending");
  assert.equal(await bob.inputValue("#unsent"),"Bob unsent alternative");
  stage="review auto sync";
  await status(robin,"Pending");
  assert.equal(await robin.inputValue("#draft"),"Alice proposed wording");
  await capture(robin,"team-review");
  await robin.click("#approve");
  await status(robin,"Completed");
  await status(alice,"Completed");
  assert.equal(await alice.textContent("#receipt"),await robin.textContent("#receipt"));
  stage="tenant isolation";
  const blue=await login(b.url,b.tenants.blue.alice,1280);
  assert.equal(await blue.textContent("#count"),"0");
  stage="studio";
  const {url,key}=a.tenants.red.studio;
  const studio=await login(url,key,1440);
  await studio.waitForFunction(()=>document.querySelectorAll("#events tr").length===3);
  assert.ok(!(await studio.textContent("body")).includes("Alice proposed wording"));
  await studio.getByRole("img",{ name:"MAPLE",exact:true }).waitFor();
  await capture(studio,"team-studio");
  await studio.click("#theme");
  await capture(studio,"team-dark");
  await studio.setViewportSize({width:1280,height:900});
  await capture(studio,"team-1280");
  await studio.evaluate(()=>document.documentElement.style.zoom="2");
  await capture(studio,"team-zoom");
  await studio.evaluate(()=>document.documentElement.style.zoom="1");
  await studio.click("#theme");
  await studio.click("#refresh");
  await studio.setViewportSize({width:360,height:850});
  await capture(studio,"team-mobile");
  for (const page of [studio,alice,bob,robin,blue]) {
    await page.click("#logout");
    await page.waitForSelector("#key");
    assert.equal(await page.inputValue("#key"),"");
  }
  assert.equal(failures,0);
  console.log("Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.");
} catch {
  console.error("Team verification failed at " + stage);
  process.exitCode=1;
} finally {
  await browser?.close();
  lines.close();
  lab.stdin.end();
  const [code]=await exit;
  clearTimeout(timer);
  if(code!==0) process.exitCode=1;
}
