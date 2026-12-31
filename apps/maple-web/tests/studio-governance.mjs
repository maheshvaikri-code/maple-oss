import { studioPage } from "./studio-page.mjs";
// Local disposable databases only. Never log launch output or credential values.
import { walkRoutes } from "./studio-routes.mjs";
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
    const shots = async name => {
      if (role !== "author") return;
      for (const colorScheme of ["dark","light"]) {
        await page.emulateMedia({ colorScheme });
        await page.waitForFunction(t => document.documentElement.dataset.theme === t, colorScheme);
        for (const [width,zoom] of [[1440,1],[1280,1],[1280,2],[640,1],[360,1]]) {
          await page.evaluate(z => document.documentElement.style.zoom = z, zoom);
          await page.setViewportSize({width,height:width === 640 ? 360 : zoom === 2 ? 720 : 1080});
          await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name + width);
          if (name === "proposal") {
            await button("Download proposal").focus();
            await page.keyboard.press("Tab");
            await page.keyboard.press("Tab");
            assert.ok(await button("Prepare proposal").evaluate(el => {
              const r = el.getBoundingClientRect();
              return el === document.activeElement && r.top >= 0 && r.bottom <= innerHeight;
            }), "Proposal focus outside viewport " + width + "x" + zoom);
          }
          if (process.env.MAPLE_STUDIO_SHOTS) await page.screenshot({path:process.env.MAPLE_STUDIO_SHOTS + "/" + [name,width,zoom,colorScheme].join("-") + ".png"});
        }
      }
      await page.setViewportSize({width:1280,height:900});
    };
    for (const route of ["extensions","distributed","investigate"])
      assert.equal((await post(route,{workspace:"other"})).status(),400);
    const { cases } = await (await post("campaign",{})).json();
    const { id } = cases.find(c => !c.passed);
    const missing = await post("investigate",{id:"00000000-0000-0000-0000-000000000000"});
    assert.equal(await missing.json(),null);
    await button("Timeline").press("Enter");
    await page.getByLabel("Run UUID").fill(id);
    await button("Investigate run").click();
    await page.getByText("intentional-mismatch · Failed", {exact:true}).waitFor();
    await page.getByText("Observe · workflow · ok", {exact:true}).waitFor();
    await shots("timeline");
    // An old response must never populate a different run's results.
    let release;
    const blocked = new Promise(resolve => { release = resolve; });
    await page.route("**/api/investigate", async route => {
      await blocked;
      await route.continue();
    }, {times:1});
    const response = page.waitForResponse(r => r.url().endsWith("/api/investigate"));
    await button("Investigate run").click();
    await page.getByText("Reading run history…",{exact:true}).waitFor();
    await page.getByLabel("Run UUID").fill(cases.find(c => c.passed).id);
    release();
    await (await response).finished();
    await page.route("**/api/investigate", route => route.abort(), {times:1});
    await button("Investigate run").click();
    await page.getByText(/Unable to read this run/).waitFor();
    assert.equal(await page.getByText("intentional-mismatch · Failed",{exact:true}).count(),0);
    await page.route("**/api/extensions", route => route.abort(), {times:1});
    await button("Extensions").click();
    await button("Retry extensions").click();
    await page.getByLabel("Find extensions").fill("inventory");
    await button("Add inventory.lookup").click();
    await page.getByText("Ready for review",{exact:false}).first().waitFor();
    await page.getByLabel("Find extensions").fill("");
    await button("Add sample.lookup 1.0.0").click();
    await page.getByText(/Add before_tool for approval checks/).waitFor();
    await button("Add before_tool").press("Enter");
    await page.getByText(/Ready for review/).waitFor();
    await shots("extensions");
    await page.route("**/api/distributed", route => route.abort(), {times:1});
    await button("Distributed").click();
    await button("Retry refresh").click();
    await page.getByText("studio_lab.lookup",{exact:true}).waitFor();
    const read = async () => (await post("distributed",{})).json();
    const initial = await read();
    const payload = {action:"disable",version:initial.version,confirm:true};
    if (role === "author") {
      for (const extra of [{secret:"forbidden"},{connector:"other"},{confirm:false}])
        assert.equal((await post("lab-connect",{...payload,...extra})).status(),400);
      await button("Disable").click();
      await button("Cancel").click();
      assert.equal((await read()).version, initial.version);
      await shots("distributed");
      for (const action of ["Disable","Enable","Rotate","Revoke"]) {
        const before = await read();
        await button(action).click();
        const saved = page.waitForResponse(r => r.url().endsWith("/api/lab-connect"));
        await button("Confirm " + action.toLowerCase()).click();
        assert.equal((await saved).status(),200);
        const after = await read();
        assert.notEqual(before.version, after.version);
        if (["Disable","Enable"].includes(action)) assert.equal(after.operations[0].enabled,action==="Enable");
        if (action==="Revoke") assert.equal(after.operations[0].credential.kind,"missing");
        assert.equal((await post("lab-connect",payload)).status(),409);
      }
      await button("Builder").click();
      const review = button("Prepare for review");
      assert.ok(await review.isDisabled());
      await button("Validate workflow").press("Enter");
      await review.click();
      await page.getByLabel("Release version").waitFor();
      await page.keyboard.press("Escape");
      await page.getByLabel("Step 1", {exact:true}).fill("updated");
      assert.ok(await review.isDisabled());
      await button("Routes").click();
      await page.locator(".routes").waitFor();
      await shots("routes");
      await walkRoutes(page);
      await page.getByLabel("Release version").fill("1.0.0");
      await button("Prepare proposal").click();
      await button("Download proposal").waitFor();
      await shots("proposal");
      const download = page.waitForEvent("download");
      await button("Download proposal").click();
      const file = await (await download).path();
      const { readFile } = await import("node:fs/promises");
      const { manifest, sha256 } = JSON.parse(await readFile(file,"utf8"));
      const { createHash } = await import("node:crypto");
      assert.equal(createHash("sha256").update(manifest).digest("hex"),sha256);
      assert.equal(JSON.parse(JSON.parse(manifest).definition).name,"invoice");
      await page.getByLabel("Release version").fill("2");
      assert.equal(await button("Download proposal").count(),0);
      await page.keyboard.press("Escape");
    } else {
      assert.equal((await post("lab-connect",payload)).status(),403);
      assert.equal((await post("sandbox",{op:"prepare"})).status(),403);
      assert.equal(await button("Rotate").count(),0);
      assert.equal(await button("Routes").count(),0);
    }
    assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length),0);
    await page.close();
  }
  assert.deepEqual(errors,[]);
  console.log("Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.");
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await finished)[0],0);
}
