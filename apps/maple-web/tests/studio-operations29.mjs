import { studioPage } from "./studio-page.mjs";
// Local disposable databases only. Never log launch output or credential values.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { mkdtemp, readFile, readdir, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";

const browser = await chromium.launch({ channel: "chrome" });
async function profile(mode, directory) {
const lab = spawn(process.env.PYTHON || "python",
  ["-m", "tests.studio_lab", mode, ...(directory ? ["--review-receipts", directory] : [])], {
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
    async function verify(name) {
      for (const colorScheme of ["dark","light"]) {
        await page.emulateMedia({colorScheme});
        await page.waitForFunction(t => document.documentElement.dataset.theme === t, colorScheme);
        for (const [width, zoom] of [[1440,1],[1280,1],[1280,2],[360,1]]) {
          await page.setViewportSize({width,height:1040});
          await page.evaluate(z => document.documentElement.style.zoom = z, zoom);
          await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), name + width + zoom);
          if (process.env.MAPLE_STUDIO_SHOTS)
            await page.screenshot({path:process.env.MAPLE_STUDIO_SHOTS + "/" + [name,width,zoom,colorScheme].join("-") + ".png"});
        }
      }
      await page.setViewportSize({width:1280,height:960});
    }
    if (mode === "--workbench") {
      assert.equal((await post("submissions", {})).status(),403);
      assert.equal(await button("Submissions").count(),0);
      for (const route of ["trends","incidents"])
        assert.equal((await post(route,{workspace:"other"})).status(),400);
      if (role === "author") {
        await page.locator("#workbench .chip.danger").first().waitFor();
        for (const theme of ["light","dark"]) {
          await page.emulateMedia({colorScheme:theme});
          await page.waitForFunction(t => document.documentElement.dataset.theme === t, theme);
          const samples = await page.locator("#workbench .chip").evaluateAll(items => {
            const lightness = rgb => rgb.match(/\d+/g).slice(0,3).reduce((sum, value, i) => {
              const c = Number(value) / 255;
              return sum + [0.2126,0.7152,0.0722][i] * (c <= 0.04045 ? c/12.92 : ((c+0.055)/1.055)**2.4);
            }, 0);
            return items.map(item => {
              const style = getComputedStyle(item);
              const fg = lightness(style.color), bg = lightness(style.backgroundColor);
              return [item.textContent,item.classList[1],style.color,(Math.max(fg,bg)+0.05)/(Math.min(fg,bg)+0.05)];
            });
          });
          const expected = new Map([["succeeded","good"],["queued","blue"],["awaiting approval","amber"],["needs reconciliation","danger"]]);
          for (const [label, cls] of expected)
            assert.ok(samples.some(([text, tone]) => text === label && tone === cls), label);
          assert.ok(new Set(samples.map(row => row[2])).size >= 4);
          assert.ok(samples.every(row => row[3] >= 4.5));
          console.log(theme, "minimum status contrast", Math.min(...samples.map(row => row[3])).toFixed(2));
        }
        await verify("Run-status");
        await button("Comparison").click();
        await page.getByRole("table",{name:"Window totals"}).locator("strong.signal-danger").first().waitFor();
        await verify("Comparison-signals");
        for (const [name,walk] of [["Trends",walkTrends],["Incidents",walkIncidents],["Extensions",walkOwnership]]) {
          await button(name).press("Enter");
          await walk(page);
          await verify(name);
        }
        const {cases} = await (await post("campaign",{})).json();
        const run = cases.find(c => !c.passed);
        await button("Timeline").click();
        await page.getByLabel("Run UUID").fill(run.id);
        await button("Investigate run").click();
        await button("Open task details").click();
        await page.getByText(run.id,{exact:false}).first().waitFor();
        assert.equal(await button("Incidents").getAttribute("aria-pressed"),"true");
      }
    } else {
      assert.equal((await post("lab-connect",{})).status(),403);
      const rows = async () => (await (await post("submissions",{})).json()).items;
      if (role === "author") {
        await button("Builder").click();
        await button("Validate workflow").press("Enter");
        await button("Prepare for review").click();
        await page.getByLabel("Release version").fill("1.0");
        await button("Prepare proposal").click();
        await button("Submit to lab").click();
        await page.getByText("Submitted for independent review.",{exact:true}).waitFor();
        await page.keyboard.press("Escape");
        const [item] = await rows();
        assert.equal(item.state,"pending");
        assert.equal((await post("submissions",{op:"approve",sha256:item.sha256,key:endpoints.approvalKey})).status(),403);
        await button("Submissions").click();
        await button("Inspect ticket 1.0").click();
        await button("Withdraw proposal").waitFor();
        assert.equal(await button("Approve proposal").count(),0);
      } else {
        await button("Submissions").click();
        await button("Inspect ticket 1.0").press("Enter");
        await page.getByLabel("Review key").fill("invalid");
        await button("Approve proposal").click();
        await page.getByText(/Review refused/).waitFor();
        assert.equal(await page.getByLabel("Review key").inputValue(),"");
        await verify("Submissions");
        await page.getByLabel("Review key").fill(endpoints.approvalKey);
        await button("Approve proposal").press("Enter");
        await page.getByText("Approved",{exact:true}).first().waitFor();
        const [item] = await rows();
        assert.equal(item.state,"approved");
        assert.equal(item.execution,"completed");
        if (directory) {
          const files = await readdir(directory);
          assert.equal(files.length, 1);
          const evidence = JSON.parse(await readFile(join(directory, files[0]), "utf8"));
          assert.equal(evidence.sha256, item.sha256);
          assert.equal(evidence.action, "approve");
          assert.equal(evidence.role, "reviewer");
          assert.deepEqual(Object.keys(evidence).sort(),
            ["action","decided","policy","role","schema","scope","sha256"]);
        }
        assert.deepEqual(item.nodes,["classify","review"]);
        assert.equal((await post("submissions",{op:"approve",sha256:item.sha256,key:endpoints.approvalKey})).status(),409);
        assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length),0);
      }
    }
    await page.close();
  }
  assert.deepEqual(errors,[]);
} finally {
  lab.stdin.end("\n");
  assert.equal((await finished)[0],0);
}
}
import { walkTrends } from "./studio-trends.mjs";
import { walkIncidents } from "./studio-incidents.mjs";
import { walkOwnership } from "./studio-ownership.mjs";
try {
  await profile("--workbench");
  await profile("--submissions");
  if (process.argv.includes("--receipts")) {
    const directory = await mkdtemp(join(tmpdir(), "maple-receipts-"));
    try {
      await profile("--submissions", directory);
      console.log("Studio receipt matched the independently approved digest.");
    } finally {
      await rm(directory, { recursive: true, force: true });
    }
  }
  console.log("Studio 29 passed with scoped incidents, trends, release pins and independent lab review.");
} finally {
  await browser.close();
}
