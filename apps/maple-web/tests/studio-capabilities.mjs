import { studioPage } from "./studio-page.mjs";
// Called after authenticating against the disposable PostgreSQL lab.
import assert from "node:assert/strict";

export async function walkCapabilities(page, capture) {
  const button = name => page.getByRole("button", { name, exact: true });
  const query = page.getByRole("searchbox");
  const scope = page.locator("#findScope");
  const count = page.locator("#found");
  const toggle = button("Switch theme");
  await (await studioPage(page, "Capabilities")).focus();
  await page.keyboard.press("Enter");
  await page.getByRole("heading", { name: "Capability map" }).waitFor();
  assert.equal(await page.locator("#results .gridrow").count(), 30);
  assert.equal(await button("Open Control Center").count(), 0);
  for (const [width, zoom] of [[1440, 1], [1280, 1], [1280, 2], [390, 1]]) {
    await page.setViewportSize({ width, height: 960 });
    await page.evaluate(value => document.documentElement.style.zoom = value, zoom);
    for (const theme of ["light", "dark"]) {
      if (await page.locator("html").getAttribute("data-theme") !== theme)
        await toggle.click();
      assert.equal(await toggle.getAttribute("aria-pressed"), String(theme === "dark"));
      const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
      assert.equal(bg, theme === "dark" ? "rgb(20, 20, 21)" : "rgb(248, 247, 242)");
      await capture(page, "capabilities-" + [width, zoom, theme].join("-"));
    }
  }
  await page.setViewportSize({ width: 1280, height: 960 });
  await page.evaluate(() => document.documentElement.style.zoom = "");
  await toggle.click();
  await scope.selectOption("Lab only");
  assert.match(await count.innerText(), /^2 of 30/);
  await query.fill("telegram");
  assert.match(await count.innerText(), /^0 of/);
  await scope.selectOption("");
  assert.match(await count.innerText(), /^1 of/);
  assert.equal(await page.locator("#results button").count(), 0);
  await query.fill("<svg onload=alert(1)>");
  assert.match(await count.innerText(), /^0 of/);
  await button("Clear filters").click();
  assert.ok(await query.evaluate(el => document.activeElement === el));
  await query.fill("registry");
  await button("Open Agents").click();
  // Reorder the actual snapshot during polling. Focus must follow identity.
  async function reorder(field) {
    const path = "**/api/snapshot";
    await page.route(path, async route => {
      const response = await route.fetch();
      const json = await response.json();
      json[field].reverse();
      await route.fulfill({ response, json });
    }, { times: 1 });
    const read = page.waitForResponse(r => r.url().endsWith("/api/snapshot"));
    await page.clock.fastForward(31000);
    await read;
    await page.waitForFunction(() => !document.getElementById("refresh").disabled);
  }
  await button("Assigned runs").first().focus();
  await reorder("agents");
  await page.keyboard.press("Enter");
  assert.equal(await count.innerText(), "1 of 4 runs · Assigned to Atlas");
  await button("Clear filters").click();
  await button("View run").last().focus();
  await reorder("runs");
  await page.keyboard.press("Enter");
  await page.getByRole("dialog").getByText("supplier-screening", { exact: true }).waitFor();
  await page.keyboard.press("Escape");
  await button("Clear filters").focus();
  await reorder("agents");
  assert.ok(await button("Clear filters").evaluate(el => document.activeElement === el));
  await (await studioPage(page, "Agents")).click();
  await query.fill("SUPPLIER");
  await scope.selectOption("Active");
  assert.equal(await count.innerText(), "1 of 4 agents");
  await button("Assigned runs").click();
  assert.equal(await count.innerText(), "1 of 4 runs · Assigned to Atlas");
  await query.fill("reconcile");
  await scope.selectOption("succeeded");
  await button("View run").click();
  await page.getByRole("dialog").getByText("supplier-screening", { exact: true }).waitFor();
  await page.keyboard.press("Escape");
  await query.fill("payment");
  assert.match(await count.innerText(), /^0 of/);
  await button("Refresh").click();
  await page.waitForFunction(() => !document.getElementById("refresh").disabled);
  assert.equal(await query.inputValue(), "payment");
  assert.match(await count.innerText(), /Assigned to Atlas/);
  await button("Clear filters").click();
  assert.equal(await count.innerText(), "4 of 4 runs");
  await query.fill("contract-review");
  await button("View run").click();
  await page.getByRole("dialog").getByText("contract-review", { exact: true }).waitFor();
  await page.keyboard.press("Escape");
  await button("Clear filters").click();
  await (await studioPage(page, "Agents")).click();
  await button("Clear filters").click();
  await (await studioPage(page, "Overview")).click();
  assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 0);
}
