import { studioPage } from "./studio-page.mjs";
// Local disposable databases only. Never log launch output or credential values.
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const browser = await chromium.launch({ channel: "chrome" });
const lab = spawn(process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--workflow-review"], {
    cwd: new URL("../../../", import.meta.url), stdio: ["pipe", "pipe", "inherit"],
  });
const finished = once(lab, "exit");
const errors = [];
try {
  const first = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    finished.then(() => { throw Error("Lab unavailable"); }),
  ]);
  const endpoints = JSON.parse(first[0]);
  for (const role of ["author", "reviewer"]) {
    const [url, token] = endpoints[role];
    const page = await browser.newPage({ reducedMotion: "reduce" });
    page.setDefaultTimeout(6000);
    const button = name => page.getByRole("button", { name, exact: true });
    const post = (route, data) => page.request.post(url + "/api/" + route, {
      headers: { Origin: url, Authorization: "Bearer " + token }, data,
    });
    page.on("pageerror", e => errors.push(e.message));
    page.on("request", r => {
      if (!r.url().startsWith(url + "/")) errors.push("external request");
    });
    await page.goto(url);
    await page.getByLabel("Session key").fill(token);
    await page.keyboard.press("Enter");
    await (await studioPage(page, "Workbench")).focus();
    await page.keyboard.press("Enter");
    await button("Awaiting approval").click();
    await page.getByText("purchase-release", { exact: true }).first().waitFor();
    assert.equal((await post("lab-connect",{action:"rotate",confirm:true,version:"1"})).status(),403);
    for (const route of ["extensions","distributed"])
      assert.equal(await (await post(route,{})).json(),null);
    const pending = (await (await post("history", {queue:"approval",cursor:""})).json()).runs[0];
    assert.equal((await post("history", {queue:"all",cursor:"",workspace:"other"})).status(),400);
    await button("Inspect run").click();
    await page.getByText("Revision history", { exact:true }).waitFor();
    await page.locator("#workbench time").first().waitFor();
    if (role === "author") {
      assert.equal(await button("Review lab approval").count(), 0);
      assert.equal((await post("lab-review", {id:pending.id})).status(),403);
      await button("Eval lab").click();
      await button("Evaluate fixture").click();
      await page.getByText("Matched output and tool order.").waitFor();
      await page.getByLabel("Observed tools, in order").fill("verify, lookup");
      await button("Evaluate fixture").click();
      await page.getByText(/trajectory mismatch/).waitFor();
      await button("Ask demo Bot").click();
      await page.getByText(/30 days|Bot is not installed/).waitFor();
      await button("Web report").click();
      const report = page.getByLabel("Web Observe report");
      const load = data => report.setInputFiles({name:"maple-web-observe.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(data))});
      const web = {producer:"maple-web",version:1,traces:[{workflow:"comparison",status:"ok",grade:"mismatch",durationMs:2}]};
      await load(web);
      await page.getByText(/1 trace · 1 mismatch/).waitFor();
      await load({...web, traces:[{...web.traces[0],workflow:"<svg>"}]});
      await page.getByText(/Invalid Web report/).waitFor();
      await button("Graph lab").click();
      await button("Validate graph").click();
      await page.getByText(/Valid graph/).first().waitFor();
      await button("Simulate path").click();
      await page.getByText(/Simulation passed/).waitFor();
      await page.getByLabel("Cost limit in units").fill("0");
      await button("Simulate path").click();
      await page.getByText(/Simulation cost limit/).waitFor();
      await button("Run scenarios").click();
      await page.getByText(/5 of 5 scenarios matched/).first().waitFor();
      await button("Evals & Observe").click();
      await page.getByText("95.00%",{exact:true}).waitFor();
      await button("By workflow").click();
      await page.getByText("supplier-screening",{exact:true}).waitFor();
      await page.getByText(/1380 tokens/).waitFor();
      if (process.env.MAPLE_STUDIO_SHOTS) {
        await page.evaluate(() => scrollTo(0,0));
        await page.screenshot({path:process.env.MAPLE_STUDIO_SHOTS + "/evals.png"});
      }
      await button("Recovery").click();
      const categories = Object.fromEntries(
        ["capacity","coordination","definitions","events","grants","mail","runs","succession","tasks"]
          .map(k => [k,{count:1,sha256:"0".repeat(64)}]));
      const buffer = Buffer.from(JSON.stringify({categories,version:1,workspace:"procurement"}) + "\n");
      const digest = createHash("sha256").update(buffer).digest("hex");
      for (const side of ["Reference","Restored"]) {
        await page.getByLabel(side+" manifest").setInputFiles({ name:"lab.json",mimeType:"application/json",buffer });
        await page.getByLabel(side+" SHA-256").fill(digest);
      }
      await button("Compare evidence").click();
      await page.getByText(/All 9 categories match/).waitFor();
      await page.getByLabel("Restored SHA-256").fill("a".repeat(64));
      await button("Compare evidence").click();
      await page.getByText(/Check both workspace exports/).waitFor();
      let release;
      const delayed = new Promise(resolve => {release = resolve;});
      await page.route("**/api/history",async route => {
        const response = await route.fetch();
        await delayed;
        await route.fulfill({response});
      },{times:1});
      const fired = page.waitForRequest(r => r.url().endsWith("/api/history"));
      await button("Run history").click();
      await fired;
      const settled = page.waitForResponse(r => r.url().endsWith("/api/history"));
      await button("Connect").click();
      release();
      await settled;
      const search = page.getByLabel("Find operation");
      await search.fill("telegram");
      await page.getByText("telegram.send",{exact:true}).waitFor();
      assert.equal(await button("Inspect run").count(),0);
      assert.equal(await page.getByText("whatsapp.send",{exact:true}).count(),0);
      await search.fill("whatsapp");
      await page.getByText("whatsapp.send",{exact:true}).waitFor();
      await button("Mailbox").click();
      await page.getByLabel("Agent address").fill("research#aroora.ai");
      await button("Check address").click();
      await page.getByText(/research%23aroora.ai/).waitFor();
    } else {
      assert.equal(await button("Graph lab").count(), 0);
      assert.equal((await post("sandbox",{op:"harness"})).status(),403);
      await button("Review lab approval").click();
      const preview = await (await post("lab-review",{id:pending.id})).json();
      const command = {id:pending.id, revision:preview.revision, key:endpoints.approvalKey};
      assert.equal((await post("lab-review",{...command,key:token})).status(),403);
      await page.getByLabel("Workflow approval key").fill("incorrect");
      await button("Approve lab revision").click();
      await page.getByText(/Workflow approval refused/).waitFor();
      await button("Refresh").click();
      await button("Inspect run").waitFor();
      assert.equal(await button("Awaiting approval").getAttribute("aria-pressed"),"true");
      await button("Inspect run").click();
      await button("Review lab approval").click();
      await page.getByLabel("Workflow approval key").fill(command.key);
      await button("Approve lab revision").click();
      await page.getByText(/Approval recorded/).waitFor();
      assert.equal((await post("lab-review",command)).status(),409);
      await button("Uncertain effects").click();
      await button("Inspect run").click();
      await page.getByText(/provider receipt/).first().waitFor();
      assert.equal(await button("Review lab approval").count(),0);
      const uncertain = (await (await post("history",{queue:"uncertain",cursor:""})).json()).runs[0];
      assert.equal((await post("lab-review",{...command,id:uncertain.id})).status(),409);
      assert.equal((await (await post("history",{queue:"uncertain",cursor:""})).json()).runs.length,1);
    }
    for (const width of [1440,1280,390,640]) {
      await page.setViewportSize({width,height:960});
      for (const theme of ["light","dark"]) {
        await page.emulateMedia({colorScheme:theme});
        await page.waitForFunction(t => document.documentElement.dataset.theme === t, theme);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
        if (process.env.MAPLE_STUDIO_SHOTS)
          await page.screenshot({path:process.env.MAPLE_STUDIO_SHOTS + "/" + [role,width,theme].join("-") + ".png"});
      }
    }
    assert.ok(!(await page.content()).includes(endpoints.approvalKey));
    assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length),0);
    await page.close();
  }
  assert.deepEqual(errors,[]);
  console.log("Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.");
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0],0);
}
