// Walk the authenticated native Studio with a real private Observe ledger.
import assert from "node:assert/strict";
import { fitWindow } from "./design-capture.mjs";

const button = (p, name) => p.getByRole("button", { name, exact: true });

export async function walkOperations(p, shots) {
  const response = p.waitForResponse((r) => r.url().endsWith("/api/operations"));
  await button(p, "Operations").press("Enter");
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
  await button(p, "Overview").click();
  await p.getByRole("heading", {name:"Overview", exact:true}).waitFor();
  console.log("Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.");
}
