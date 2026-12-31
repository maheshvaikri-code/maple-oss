import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const browser = await chromium.launch({channel:"chrome"});
const lab = spawn(process.env.PYTHON || "python", ["-m","tests.studio_lab","--unified"], {
  cwd:new URL("../../../",import.meta.url),stdio:["pipe","pipe","inherit"],
});
const finished = once(lab,"exit");
try {
  const [line] = await Promise.race([once(createInterface({input:lab.stdout}),"line"),
    finished.then(() => {throw Error("Lab unavailable");})]);
  const [url,key] = JSON.parse(line).author;
  const page = await browser.newPage({reducedMotion:"reduce",colorScheme:"light"});
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on("pageerror",e => errors.push(e.message));
  page.on("request",r => {if (!r.url().startsWith(url + "/")) errors.push("external request");});
  await page.goto(url);
  await page.getByLabel("Session key").fill(key);
  await page.keyboard.press("Enter");
  const root = page.locator("#workbench");
  const open = async name => {
    const search = page.getByLabel("Find a page");
    await search.fill(name);
    await search.press("Enter");
    await page.getByRole("heading",{name,exact:true}).first().waitFor();
    await root.waitFor();
  };
  const button = name => root.getByRole("button",{name,exact:true});
  await page.route("**/api/history",route => route.fulfill({status:503,body:""}),{times:1});
  await open("Tasks & Queues");
  await button("Retry history").press("Enter");
  const task = root.getByLabel("Find task, agent or state");
  await task.fill("unmatched-task");
  assert.equal(await button("Inspect run").count(),0);
  await task.fill("");
  await button("Inspect run").first().press("Enter");
  await root.locator("time").first().waitFor();
  await open("Durable State");
  await button("Explore revisions").first().click();
  await root.getByLabel("Event type").selectOption({index:1});
  await root.locator("time").first().waitFor();
  await open("Distributed Runtime");
  await root.getByLabel("Runtime filter").selectOption("Remote only");
  await root.getByText("0 of 1 reported operations").waitFor();
  await open("Secrets");
  await root.getByLabel("Credential filter").selectOption("OAuth");
  await root.getByText("0 of 1 reported bindings").waitFor();
  await button("Rotate").click();
  await button("Cancel").click();
  assert.ok(await button("Rotate").evaluate(el => document.activeElement === el));
  let responseStatus;
  await page.route("**/api/lab-connect",async route => {
    responseStatus = (await route.fetch()).status();
    await route.abort();
  },{times:1});
  await button("Revoke").click();
  await button("Confirm revoke").click();
  await root.getByText(/Change unconfirmed/).waitFor();
  assert.equal(responseStatus,200);
  assert.equal(await root.getByLabel("Credential filter").count(),0);
  await button("Retry refresh").click();
  await root.getByText("Binding missing",{exact:true}).waitFor();
  await open("Benchmarks");
  await root.getByLabel("Minimum mean quality").fill("0");
  await root.getByText("Meets target").first().waitFor();
  await root.getByLabel("Group results by").selectOption("Workflow");
  await open("Connectors");
  await root.getByLabel("Find operation").fill("telegram.send");
  await page.route("**/api/installed",route => route.fulfill({status:503,body:""}),{times:1});
  await button("Check installation").click();
  await root.getByText(/Installation unavailable/).waitFor();
  await button("Check installation").click();
  await root.getByText("Not installed.").waitFor();
  await open("Web Fleet");
  const traces = ["pass","mismatch"].map((grade,i) => ({workflow:"summary",grade,status:"ok",durationMs:i+3}));
  await root.getByLabel("Web Observe report").setInputFiles({name:"report.json",mimeType:"application/json",
    buffer:Buffer.from(JSON.stringify({producer:"maple-web",version:1,traces}))});
  await root.getByLabel("Trace grade").selectOption("mismatch");
  await root.getByText("1 shown · p95 4.0 ms").waitFor();
  await open("Recovery");
  for (const side of ["Reference","Restored"]) {
    const categories = Object.fromEntries(["capacity","coordination","definitions","events","grants","mail","runs","succession","tasks"]
      .map(k => [k,{count:k==="tasks" && side==="Restored" ? 2 : 1,sha256:"0".repeat(64)}]));
    const buffer = Buffer.from(JSON.stringify({categories,version:1,workspace:"procurement"})+"\n");
    await root.getByLabel(side+" manifest").setInputFiles({name:"lab.json",mimeType:"application/json",buffer});
    await root.getByLabel(side+" SHA-256").fill(createHash("sha256").update(buffer).digest("hex"));
  }
  await button("Compare evidence").click();
  await root.getByLabel("Category comparison").selectOption("Differences only");
  await root.getByText("Restored count 2").waitFor();
  assert.equal(await root.locator(".bench-line").count(),1);
  for (const theme of ["light","dark"]) {
    if (theme==="dark") await page.locator("#theme").click();
    for (const [width,zoom] of [[1440,1],[1280,1],[390,1],[1280,2]]) {
      await page.setViewportSize({width,height:940});
      await page.evaluate(z => {document.body.style.zoom=z; scrollTo(0,0);},zoom);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth+1));
      await root.getByLabel("Category comparison").scrollIntoViewIfNeeded();
      if (process.env.MAPLE_STUDIO_SHOTS)
        await page.screenshot({path:process.env.MAPLE_STUDIO_SHOTS+"/recovery-"+[theme,width,zoom].join("-")+".png"});
    }
    await page.evaluate(() => {document.body.style.zoom="";});
  }
  assert.deepEqual(errors,[]);
  console.log("Workbench actions passed for queues, revisions, runtime, credentials, targets, installation, traces and recovery.");
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0],0);
}
