import { studioPage } from "./studio-page.mjs";
// Walk the authenticated native Studio with a real private Observe ledger.
import assert from "node:assert/strict";
import { fitWindow } from "./design-capture.mjs";

const button = (p, name) => p.getByRole("button", { name, exact: true });

export async function walkOperations(p, shots) {
  await (await studioPage(p, "Access Policies")).click();
  await button(p, "Add rule").click();
  await p.getByLabel("Role", { exact: true }).fill("reader");
  await p.getByLabel("Path, e.g. /healthz").fill("/v1/jobs");
  await p.getByLabel("Scope, e.g. health:read").fill("jobs:read");
  await p.getByLabel("Purpose").fill("ops");
  await button(p, "Save to draft").click();
  await button(p, "Discard").waitFor();
  const response = p.waitForResponse((r) => r.url().endsWith("/api/operations"));
  await (await studioPage(p, "Health")).press("Enter");
  const sample = await (await response).json();
  assert.equal(sample.runtime.agents, 4);
  assert.equal(sample.observe.tokens, "6120");
  assert.equal(sample.observe.errors, 1);
  assert.equal(sample.observe.minutes_left, 110);
  assert.ok(!JSON.stringify(sample).includes("test-only-secret"));
  const trace = button(p, "Trace supplier-screening-01");
  await trace.waitFor();
  for (const colorScheme of ["light", "dark"]) {
    await p.emulateMedia({ colorScheme });
    await p.waitForFunction((t) => document.documentElement.dataset.theme === t, colorScheme);
    for (const [width, zoom] of [[1440, 1], [1280, 1], [1280, 2], [390, 1]]) {
      await p.setViewportSize({ width, height: 1024 });
      await p.evaluate((z) => {document.documentElement.style.zoom = z; window.scrollTo(0,0);}, zoom);
      assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      if (shots) {
        await fitWindow(p);
        await p.screenshot({path: shots + "/operations-" + colorScheme + "-" + width + "-" + zoom + ".png"});
      }
    }
  }
  await p.setViewportSize({ width: 1440, height: 1024 });
  await button(p, "Errors only").press("Enter");
  assert.equal(await p.locator(".ops-trigger").count(), 1);
  await trace.press("Enter");
  assert.equal(await p.locator(".ops-span").count(), 3);
  await p.locator(".ops-span").filter({hasText:"connector"}).getByText("Parent score").waitFor();
  if (shots) {
    await trace.scrollIntoViewIfNeeded();
    await p.screenshot({path: shots + "/trace.png"});
  }
  const route = "**/api/operations";
  await p.route(route, (req) => req.fulfill({status:503,json:{}}));
  await button(p, "Refresh").click();
  await p.getByText(/previous sample is shown/).waitFor();
  await p.unroute(route);
  await button(p, "Retry").click();
  await p.getByText(/previous sample is shown/).waitFor({state:"hidden"});
  assert.equal(await trace.getAttribute("aria-expanded"), "true");
  await button(p, "All traces").click();
  assert.equal(await p.locator(".ops-trigger").count(), 4);
  await p.route(route, (req) => req.fulfill({json: {
    ...sample, observe: {...sample.observe, partial: true, minutes_left: null},
  }}));
  await button(p, "Refresh").click();
  await p.getByText(/Metrics cover retained events only/).waitFor();
  await p.unroute(route);
  // Wait for a real automatic sample while an unrelated draft is pending.
  const poll = await p.waitForResponse((r) => r.url().endsWith("/api/operations"), {timeout: 35000});
  assert.equal((await poll.json()).observe.partial, false);
  await p.getByText(/Metrics cover retained events only/).waitFor({state: "hidden"});
  // Keep the snapshot outstanding while inspecting the retained draft.
  const snapshot = "**/api/snapshot";
  async function heldSnapshot(action) {
    let release;
    const gate = new Promise(resolve => { release = resolve; });
    await p.route(snapshot, async request => {
      await gate;
      await request.continue();
    }, { times: 1 });
    const started = p.waitForRequest(snapshot);
    try {
      if (action === "Access policy") await (await studioPage(p, "Access Policies")).click();
      else await button(p, action).click();
      await started;
      await p.getByText("/v1/jobs", {exact:true}).waitFor();
      assert.equal(await p.locator("main").getAttribute("aria-busy"), "true", action);
      assert.equal(await button(p, "Discard").count(), 0);
      assert.ok(await p.locator("main").evaluate(el => el.inert));
    } finally {
      release();
    }
    await button(p, "Discard").waitFor();
    assert.ok(await p.locator("main").evaluate(el => el === document.activeElement));
    await p.getByText("/v1/jobs", {exact: true}).waitFor();
  }
  await heldSnapshot("Access policy");
  // A failed snapshot must also restore the existing navigation and retry.
  await (await studioPage(p, "Health")).click();
  await trace.waitFor();
  await p.route(snapshot, req => req.fulfill({ status:503, json:{} }), { times:1 });
  await (await studioPage(p, "Access Policies")).click();
  await p.getByText(/Showing data from/).waitFor();
  assert.equal(await p.locator("main").evaluate(el => el.inert || el.hasAttribute("aria-busy")), false);
  await p.getByText("/v1/jobs", {exact:true}).waitFor();
  await heldSnapshot("Retry");
  await p.getByText(/Showing data from/).waitFor({state:"hidden"});
  await p.getByText("/v1/jobs", {exact:true}).waitFor();
  await button(p, "Discard").click();
  await button(p, "Discard draft").click();
  await (await studioPage(p, "Overview")).click();
  await p.getByRole("heading", {name:"Overview", exact:true}).waitFor();
  console.log("Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.");
}
