// One fresh, isolated fleet per engine. Receive grants only over stdin.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { chromium, firefox, webkit } from "playwright";

const { origin, codes, engine } = JSON.parse(readFileSync(0, "utf8"));
const browser = await ({ chromium, firefox, webkit })[engine].launch(
  engine === "chromium" ? { channel: "chrome" } : {},
);
const problems = [];
const shots = process.env.MAPLE_FLEET_SHOTS;
const snap = async (page, name) => {
  if (shots) await page.screenshot({path:join(shots,engine+"-"+name+".png"),fullPage:true});
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth+1), name);
};
async function login(actor) {
  const page = await browser.newPage({reducedMotion:"reduce",viewport:{width:1280,height:900}});
  page.setDefaultTimeout(10000);
  page.on("pageerror",e=>problems.push(e.message));
  page.on("response",r=>{
    if(!r.ok() && r.url().endsWith("/exchange")) console.log("HTTP",r.status(),r.request().headers().origin);
  });
  await page.route("**/*",route=>{
    if(new URL(route.request().url()).origin===origin)return route.continue();
    problems.push("external request");
    return route.abort();
  });
  await page.goto(origin);
  const input = page.locator("#assertion");
  await input.fill(codes[actor]);
  await page.locator("#signin").focus();
  await page.keyboard.press("Enter");
  await page.locator("#refresh").waitFor().catch(async err=>{
    console.error("Login unavailable", await page.locator("#status").textContent(), problems);
    throw err;
  });
  const storage = await page.evaluate(()=>JSON.stringify([localStorage, sessionStorage, location.href]));
  assert(!storage.includes(codes[actor]));
  return page;
}
async function refresh(page) {
  const response=page.waitForResponse(r=>r.url()===origin+"/api/snapshot");
  await page.locator("#refresh").click();
  const result=await response;
  assert.equal(result.status(),200);
  return result.json();
}
async function until(page,status,parent=null) {
  for(let i=0;i<32;i++){
    const data=await refresh(page);
    const run=data.runs.find(r=>r.status===status && r.parent===parent);
    if(run)return run;
    await new Promise(resolve=>setTimeout(resolve,250));
  }
  throw new Error("missing run state "+status);
}
async function inspect(page,id) {
  await page.locator('[data-id="'+id+'"]').first().click();
  await page.locator("#detail").waitFor();
}
try {
  const runner=await login("alice");
  await snap(runner,"empty");
  await runner.locator("#topic").selectOption("delivery");
  await runner.locator("#units").fill("3");
  // A committed submission must remain acknowledged if the subsequent read fails.
  await runner.route("**/api/snapshot",route=>route.abort(),{times:1});
  await runner.locator("#submit").click();
  await runner.locator("#status").filter({hasText:"without resubmitting"}).waitFor();
  const reviewer=await login("robin");
  const root=await until(reviewer,"interrupted");
  await inspect(reviewer,root.id);
  await reviewer.locator("#approve").waitFor();
  await snap(reviewer,"approval");
  const decisions = [];
  reviewer.on("request",r=>{
    if (r.url().endsWith("/decide")) decisions.push(r.postDataJSON());
  });
  await reviewer.evaluate(()=>{
    const request = window.fetch;
    window.fetch = async (...args)=>{
      const response=await request(...args);
      if(response.ok && response.url.endsWith("/decide")){
        window.fetch=request;
        throw new TypeError("lost acknowledgement");
      }
      return response;
    };
  });
  await reviewer.locator("#approve").click();
  await reviewer.locator("#retry").waitFor();
  const done=await until(runner,"completed");
  assert.equal(done.id,root.id);
  // A snapshot replaces the run buttons before the selected detail resolves.
  let resumeDetail;
  const held = new Promise(resolve => { resumeDetail = resolve; });
  const request = reviewer.waitForRequest(r => r.url() === origin + "/api/get");
  await reviewer.route("**/api/get", async route => {
    await held;
    await route.continue();
  }, { times: 1 });
  await refresh(reviewer);
  await request;
  const refreshed = reviewer.locator('[data-id="' + root.id + '"]');
  const blocked = await refreshed.isDisabled();
  resumeDetail();
  assert.equal(blocked, true);
  await reviewer.locator("#refresh:enabled").waitFor();
  assert.equal(await refreshed.isEnabled(), true);
  await reviewer.locator("#approve").waitFor({state:"hidden"});
  await reviewer.locator("#retry").click();
  await reviewer.locator("#retry").waitFor({state:"hidden"});
  assert.equal(decisions.length,2);
  assert.deepEqual(decisions[0],decisions[1]);
  await inspect(runner,root.id);
  await runner.locator("#branch").waitFor();
  await snap(runner,"complete");
  await runner.locator("#theme").click();
  for(const width of [1440,640,375]){
    await runner.setViewportSize({width,height:900});
    await snap(runner,"alternate-"+width);
  }
  await runner.setViewportSize({width:1280,height:900});
  await runner.locator("#edit").check();
  await runner.locator("#newtopic").selectOption("billing");
  await runner.locator("#newunits").fill("4");
  await runner.locator("#branch").click();
  const child=await until(reviewer,"interrupted",root.id);
  await inspect(reviewer,child.id);
  await reviewer.getByText("delivery → billing",{exact:true}).waitFor();
  await reviewer.locator("#deny").click();
  await until(runner,"completed",root.id);
  const operator=await login("sam");
  const overview=await refresh(operator);
  assert.equal(overview.metrics.completed,2);
  assert(overview.metrics.tokens>0);
  assert(overview.audit.length>0);
  await snap(operator,"operator");
  await operator.getByRole("button",{name:"Pause worker-1"}).click();
  await operator.getByRole("button",{name:"Resume worker-1"}).click();
  await operator.getByRole("button",{name:"Pause worker-1"}).waitFor();
  const output=operator.waitForEvent("download");
  await operator.locator("#export").click();
  const events=JSON.parse(readFileSync(await (await output).path(),"utf8"));
  assert.equal(events.length,4);
  assert.equal(JSON.stringify(events).includes("billing"),false);
  await operator.setViewportSize({width:1280,height:900});
  await operator.evaluate(()=>document.documentElement.style.zoom="2");
  await snap(operator,"zoom");
  await operator.evaluate(()=>document.documentElement.style.zoom="1");
  await operator.locator("#actor").fill("alice");
  const revoked=operator.waitForResponse(r=>r.url()===origin+"/api/revoke");
  operator.once("dialog", dialog => dialog.accept());
  await operator.locator("#revoke").click();
  assert.equal((await revoked).status(),200);
  const forbidden=runner.waitForResponse(r=>r.url()===origin+"/api/snapshot");
  await runner.locator("#refresh").click();
  assert.equal((await forbidden).status(),403);
  await runner.locator("#assertion").waitFor();
  await operator.locator("#logout").click();
  await operator.locator("#assertion").waitFor();
  assert.deepEqual(problems,[]);
  console.log(engine+" fleet passed: role isolation, review, branch, deny, metrics, revoke, logout, responsive layouts");
} finally { await browser.close(); }
