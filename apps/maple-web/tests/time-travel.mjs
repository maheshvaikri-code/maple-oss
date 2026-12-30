// The lab prints a private, single-use startup envelope. Never forward it to test logs.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { readFileSync } from "node:fs";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const browser = await chromium.launch({ channel: "chrome" });
const lab = spawn(process.env.PYTHON || "python", ["-m", "tests.time_travel_lab"], {
  cwd: new URL("../../../", import.meta.url), stdio: ["pipe", "pipe", "inherit"],
});
const exit = once(lab, "exit");
try {
  const [line] = await Promise.race([
    once(createInterface({ input: lab.stdout }), "line"),
    exit.then(() => { throw Error("Lab unavailable"); }),
  ]);
  const { url, key } = JSON.parse(line);
  const origin = new URL(url).origin;
  const page = await browser.newPage({ reducedMotion: "reduce", colorScheme: "light" });
  page.setDefaultTimeout(6000);
  const errors = [];
  const loc = selector => page.locator(selector);
  const press = keyName => page.keyboard.press(keyName);
  const stage = name => page.getByRole("button", { name: new RegExp(name) });
  const text = pattern => page.getByText(pattern).first().waitFor();
  const login = async secret => {
    try {
      await page.getByLabel("Session key").fill(secret);
    } catch {
      throw Error("Cannot fill session key");
    }
    await press("Enter");
  };
  const capture = async name => {
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (process.env.MAPLE_AXE_PATH) {
      const issues = await page.evaluate(async () => (await axe.run(document, {
        runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
      })).violations.map(v => [v.id, v.nodes.map(n => n.target)]));
      assert.deepEqual(issues, []);
    }
    if (process.env.MAPLE_TRAVEL_SHOTS) {
      const size = page.viewportSize();
      await page.setViewportSize({ ...size, height: await page.evaluate(() => document.documentElement.scrollHeight) });
      await page.evaluate(async () => {
        window.scrollTo(0, 0);
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      });
      await page.screenshot({ path: process.env.MAPLE_TRAVEL_SHOTS + "/" + name + ".png" });
      await page.setViewportSize(size);
    }
  };
  page.on("pageerror", () => errors.push("script error"));
  page.on("console", message => { if (message.text().includes(key)) errors.push("key logged"); });
  page.on("request", request => {
    const address = new URL(request.url());
    if (address.origin !== origin || address.search) errors.push("unexpected destination");
    if (address.pathname.startsWith("/api/") &&
        (request.method() !== "POST" || request.headers()["content-type"] !== "application/json" ||
          (request.postData() || "").includes(key))) errors.push("invalid API request");
  });
  await page.goto(url);
  if (process.env.MAPLE_AXE_PATH) await page.evaluate(readFileSync(process.env.MAPLE_AXE_PATH, "utf8"));
  async function inspect(name) {
    for (const scheme of ["light", "dark"]) {
      if (scheme === "dark") await loc("#theme").click();
      await page.mouse.move(0, 0);
      const colors = await page.evaluate(() => [
        getComputedStyle(document.documentElement).backgroundColor,
        getComputedStyle(document.querySelector("section")).backgroundColor,
        getComputedStyle(document.querySelector("#fork")).backgroundColor,
        getComputedStyle(document.querySelector("#fork")).color,
      ]);
      assert.deepEqual(colors, [
        scheme === "dark" ? "rgb(20, 20, 21)" : "rgb(248, 247, 242)",
        scheme === "dark" ? "rgb(30, 30, 31)" : "rgb(255, 255, 255)",
        "rgb(255, 74, 38)", "rgb(20, 20, 21)",
      ]);
      // A 1280px viewport at 200% has 640 CSS pixels available.
      for (const width of [1440, 1280, 640, 390, 320]) {
        await page.setViewportSize({ width, height: width === 640 ? 450 : 900 });
        await capture(name + "-" + scheme + "-" + width);
        if (width === 1280) {
          await page.evaluate(() => document.body.style.zoom = "200%");
          await capture(name + "-" + scheme + "-zoom");
          await page.evaluate(() => document.body.style.zoom = "");
        }
      }
    }
    await loc("#theme").click();
  }
  await capture("signin");
  await login("denied");
  await text(/Access denied/);
  assert(await loc("#key").evaluate(input => !input.value && input === document.activeElement));

  await page.route("**/api/snapshot", route => route.fulfill({ json: { tenant: "red", runs: [] } }), { times: 1 });
  await login(key);
  await text(/No recorded runs/);
  await loc("#refresh").click();
  await text("Offers state");
  await inspect("original");
  await loc("#runs").focus();
  assert.equal(await loc("#runs option").count(), 1);
  const original = await loc("#runs").inputValue();
  await press("Tab");
  await press("Tab");
  assert(await stage("Request").evaluate(button => button === document.activeElement));
  await press("Enter");
  await text("Request state");
  assert.equal(await loc("#state table").count(), 0);

  await page.route("**/api/replay", route => route.fulfill({ status: 409 }), { times: 1 });
  await stage("Offers").click();
  await text(/History is stale/);
  assert(await loc("#heading").getByText("Request state").isVisible());
  await stage("Offers").click();
  await text("Offers state");
  await loc("#fork").click();
  await text(/Change a setting/);
  await loc("#agent").selectOption("speed");
  await loc("#model").selectOption("detailed");

  // Lose a real, successful response. Retry must recover that exact branch.
  const requests = [];
  let saved;
  let release;
  const waitForRelease = new Promise(resolve => { release = resolve; });
  await page.route("**/api/branch", async route => {
    requests.push(route.request().postDataJSON());
    if (requests.length > 1) return route.continue();
    const response = await route.fetch();
    saved = (await response.json()).run.id;
    await waitForRelease;
    await route.fulfill({ status: 503 });
  });
  await loc("#fork").focus();
  await press("Enter");
  await text(/Creating branch/);
  assert(await loc("#fork").isDisabled());
  await press("Enter");
  release();
  await text(/Branch result unknown/);
  assert.equal(await loc("#agent").inputValue(), "speed");
  await loc("#fork").click();
  await text(/Branch saved/);
  assert.deepEqual(requests[0], requests[1]);
  assert.equal(await loc("#runs").inputValue(), saved);
  assert(await loc("#result").evaluate(title => title === document.activeElement));
  await text(/Review required/);
  await text(/Reused 2 of 4/);
  assert.match(await loc("#state").innerText(), /Consider Birch/);
  assert.match(await loc("#metrics").innerText(), /Alder\s+Birch/);
  assert.match(await loc("#metrics").innerText(), /\+\$200/);
  assert.match(await loc("#metrics").innerText(), /\+80,000/);
  assert(await loc("#branch").isHidden());

  await inspect("comparison");

  await stage("Selection").click();
  await text("Selection state");
  assert(await loc("#agent").isHidden());
  await loc("#model").selectOption("brief");
  await loc("#fork").click();
  await text(/Reused 3 of 4/);
  // A newly created branch may differ from PostgreSQL JSONB in key order.
  await loc("#replay").click();
  await text(/Draft replayed|History is stale/);
  assert.match(await loc("#notice").innerText(), /Draft replayed/);
  await page.route("**/api/replay", async route => {
    const response = await route.fetch();
    const json = await response.json();
    json.frame.state.offers[0].price++;
    await route.fulfill({ response, json });
  }, { times: 1 });
  await loc("#replay").click();
  await text(/History is stale/);
  assert.match(await loc("#state").innerText(), /\$900/);
  assert.deepEqual(requests[2].changes, { model: "brief" });
  assert.notEqual(requests[2].requestId, requests[0].requestId);
  await loc("#parent").click();
  await text(/Reused 2 of 4/);
  assert.equal(await loc("#runs").inputValue(), saved);
  await loc("#refresh").click();
  await text("Offers state");
  assert.equal(await loc("#runs option").count(), 3);
  assert.equal(await loc("#runs").inputValue(), original);
  await stage("Draft").click();
  await text("Draft state");
  assert.match(await loc("#state").innerText(), /Consider Alder/);
  await page.route("**/api/compare", route => route.fulfill({ json: { reusedStages: 2 } }), { times: 1 });
  await loc("#runs").selectOption(saved);
  await text(/Could not load saved evidence/);
  assert.equal(await loc("#runs").inputValue(), original);
  assert.match(await loc("#state").innerText(), /Consider Alder/);
  await loc("#runs").selectOption(saved);
  await text(/Reused 2 of 4/);
  await stage("Request").click();
  await text("Request state");
  await loc("#budget").fill("100");
  await page.route("**/api/branch", route => route.fulfill({ status: 400 }), { times: 1 });
  await loc("#fork").click();
  await text(/lab rejected/);
  assert.equal(await loc("#budget").inputValue(), "100");
  await loc("#fork").click();
  await text(/Reused 1 of 4/);
  assert.match(await loc("#state").innerText(), /No eligible offer/);
  assert.match(await loc("#metrics").innerText(), /N\/A/);
  assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length));
  assert(!(await page.content()).includes(key));
  await loc("#logout").click();
  assert(await loc("#key").evaluate(input => !input.value && input === document.activeElement));
  assert(!(await page.content()).includes(saved));
  await login(key);
  await text("Offers state");
  await page.route("**/api/replay", route => route.fulfill({ status: 403 }), { times: 1 });
  await loc("#replay").click();
  await text(/Access denied/);
  assert(await loc("#workspace").isHidden());
  assert(!(await page.content()).includes(original));
  assert.deepEqual(errors, []);
  console.log("Time Travel · login, replay, stale recovery, exact retry, nested comparison, layouts and logout passed");
} finally {
  lab.stdin.end("\n");
  await browser.close();
  assert.equal((await exit)[0], 0);
}
