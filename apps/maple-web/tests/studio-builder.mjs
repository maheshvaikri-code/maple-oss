import { studioPage } from "./studio-page.mjs";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

export async function walkBuilder(page) {
  const view = page.locator(".builder");
  const button = name => view.getByRole("button", { name, exact: true });
  const field = name => view.getByLabel(name, { exact: true });
  const status = view.getByRole("status");
  const check = button("Validate workflow");
  const save = button("Export JSON");
  await field("Workflow name").fill("ticket");
  await field("Step 1").fill("__end__");
  await check.click();
  assert.equal(await field("Step 1").getAttribute("aria-invalid"), "true");
  await field("Step 1").fill("review");
  await check.click();
  assert.match(await status.innerText(), /unique/);
  await field("Step 1").fill("classify");
  await button("Add step").press("Enter");
  assert.ok(await field("Step 3").evaluate(el => el === document.activeElement));
  await field("Step 3").fill("notify");
  await page.getByRole("button", {name:"Builder", exact:true}).click();
  assert.equal(await view.locator("ol input").count(), 3, "Reselecting Builder must preserve the draft");
  await (await studioPage(page, "Workbench")).click();
  assert.equal(await field("Step 3").inputValue(), "notify");
  await button("Move step 3 up").press("Space");
  assert.equal(await field("Step 2").inputValue(), "notify");
  await button("Remove step 3").press("Enter");
  await button("Undo removal").click();
  assert.equal(await field("Step 3").inputValue(), "review");

  let release;
  const wait = new Promise(resolve => { release = resolve; });
  const url = "**/api/sandbox";
  await page.route(url, async route => {
    await wait;
    await route.fallback();
  }, { times: 1 });
  const sent = page.waitForRequest(url);
  await check.click();
  await sent;
  await field("Step 2").fill("route");
  release();
  await page.waitForFunction(() => !document.querySelector(".builder .primary").disabled);
  assert.match(await status.innerText(), /changed/);
  assert.ok(await save.isDisabled());
  await page.route(url, route => route.abort(), { times: 1 });
  await check.click();
  await status.getByText(/Try again/).waitFor();
  await check.click();
  await status.getByText(/Valid workflow/).waitFor();
  const file = page.waitForEvent("download");
  await save.click();
  const graph = JSON.parse(await readFile(await (await file).path(), "utf8"));
  assert.deepEqual(graph, {
    version: 1, name: "ticket", entry: "classify", inputs: [], state: {},
    nodes: { classify: { next: "route" }, route: { next: "review" }, review: { next: "__end__" } },
  });
  await field("Cost limit in units").fill("0");
  await button("Simulate cost").click();
  await status.getByText(/cost limit · 0 units/).waitFor();
  await field("Cost limit in units").fill("3");
  await button("Simulate cost").click();
  await status.getByText(/3 units · classify → route → review/).waitFor();
  const size = page.viewportSize();
  const theme = await page.locator("html").getAttribute("data-theme");
  await page.setViewportSize({ width: 360, height: 800 });
  await page.evaluate(() => document.documentElement.dataset.theme = "dark");
  assert.ok(await view.evaluate(el => [...el.querySelectorAll(".panel")].every(panel => panel.scrollWidth <= panel.clientWidth)));
  await page.evaluate(value => {
    if (value === null) delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = value;
  }, theme);
  await page.setViewportSize(size);
  for (let i = 3; i; i--) await button("Remove step " + i).click();
  await check.click();
  assert.match(await status.innerText(), /Add a step/);
}
