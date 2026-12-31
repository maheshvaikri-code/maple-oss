import { studioPage } from "./studio-page.mjs";
// Local disposable databases only. Never log launch output or credential values.
import { walkBuilder } from "./studio-builder.mjs";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const browser = await chromium.launch({ channel: "chrome" });
const lab = spawn(process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", "--workbench"], {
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
    for (const name of ["comparison", "installed", "campaign"]) {
      for (const body of [{tenant:"other"}, {workspace:"other"}, {op:"start"}])
        assert.equal((await post(name, body)).status(), 400);
    }
    await button("Campaign").press("Enter");
    assert.ok(await button("Campaign").evaluate(el => document.activeElement === el), "Preserve keyboard focus on tool selection");
    await page.getByText("3 passed · 1 failed", {exact:true}).waitFor();
    await button("View revisions for intentional-mismatch").click();
    await page.getByText("completed",{exact:true}).waitFor();
    const campaign = await (await post("campaign", {})).json();
    assert.equal(campaign.cases.length, 4);
    assert.equal(new Set(campaign.cases.map(row => row.worker)).size, 2);
    assert.equal(campaign.replayed, 0);
    assert.equal(campaign.cases.filter(row => !row.passed).length, 1);
    for (const row of campaign.cases) {
      assert.deepEqual(Object.keys(row).sort(), ["id","name","passed","worker"]);
      const history = await (await post("timeline",{id:row.id})).json();
      assert.ok(history.events.some(event => event.kind === "completed"));
    }
    await button("Installed").click();
    await page.getByText("catalog.lookup",{exact:true}).waitFor();
    const find = page.getByRole("searchbox", {name:"Find installed operation"});
    await find.fill("inventory");
    await page.getByText("inventory.lookup",{exact:true}).waitFor();
    assert.equal(await page.getByText("catalog.lookup",{exact:true}).count(),0);
    await find.fill("");
    await button("Comparison").click();
    await page.getByRole("heading",{name:"Observe comparison"}).waitFor();
    const comparison = await (await post("comparison", {})).json();
    assert.ok(comparison.previous.count && comparison.current.count);
    assert.equal(JSON.stringify(comparison).includes("private-model"),false);
    for (const section of ["Comparison","Installed","Campaign"]) {
      await button(section).click();
      if (section === "Comparison") await page.getByRole("table",{name:"Window totals"}).waitFor();
      if (section === "Installed") await page.getByText("catalog.lookup",{exact:true}).waitFor();
      if (section === "Campaign") await page.getByText("3 passed · 1 failed",{exact:true}).waitFor();
      for (const [width,zoom] of [[1440,1],[1280,1],[1280,2],[390,1]]) {
        await page.setViewportSize({width,height:960});
        await page.evaluate(z => document.documentElement.style.zoom = z, zoom);
        for (const theme of ["light","dark"]) {
          await page.emulateMedia({colorScheme:theme});
          await page.waitForFunction(t => document.documentElement.dataset.theme === t, theme);
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),section);
          await page.waitForFunction(() => {
            const tab = document.querySelector("#workbench > .bench-tools [aria-pressed=true]");
            const rect = tab.getBoundingClientRect();
            const box = tab.parentElement.getBoundingClientRect();
            return rect.left >= box.left-1 && rect.right <= box.right+1;
          }, null, {timeout:1500});
          if (process.env.MAPLE_STUDIO_SHOTS && role === "author") {
            await page.evaluate(() => scrollTo(0,0));
            await page.screenshot({path:process.env.MAPLE_STUDIO_SHOTS + "/" + [section,width,zoom,theme].join("-") + ".png"});
          }
        }
      }
    }
    await page.evaluate(() => document.documentElement.style.zoom = "");
    await page.setViewportSize({width:1280,height:960});
    if (role === "author") {
      await button("Builder").click();
      await page.locator(".builder").waitFor();
      if (process.env.MAPLE_STUDIO_SHOTS) {
        await page.evaluate(() => scrollTo(0,0));
        await page.screenshot({path:process.env.MAPLE_STUDIO_SHOTS + "/builder.png"});
      }
      await walkBuilder(page);
    } else {
      assert.equal(await button("Builder").count(),0);
      assert.equal((await post("sandbox",{op:"harness"})).status(),403);
    }
    assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length),0);
    await page.close();
  }
  assert.deepEqual(errors,[]);
  console.log("Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.");
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0],0);
}
