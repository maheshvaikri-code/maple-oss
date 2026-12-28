import assert from "node:assert/strict";

export async function walkRoutes(page) {
  const view = page.locator(".routes");
  const field = name => view.getByLabel(name, { exact: true });
  const button = name => view.getByRole("button", { name, exact: true });
  const status = view.getByRole("status");
  const validate = button("Validate routes");
  const review = button("Prepare for review");
  await field("Value 1").fill("");
  await validate.press("Enter");
  assert.equal(await field("Value 1").getAttribute("aria-invalid"), "true");
  await field("Value 1").fill("flagged");
  await validate.press("Enter");
  assert.match(await status.innerText(), /unique/);
  await field("Value 1").fill("clear");
  await button("Add path").press("Enter");
  assert.ok(await field("Value 3").evaluate(el => el === document.activeElement));
  await field("Value 3").fill("late");
  await field("Node 3").fill("escalate");
  await button("Remove path 3").press("Enter");
  await button("Undo removal").press("Space");
  assert.equal(await field("Node 3").inputValue(), "escalate");

  const url = "**/api/sandbox";
  let release;
  const hold = new Promise(resolve => { release = resolve; });
  await page.route(url, async route => {
    await hold;
    await route.fallback();
  }, { times: 1 });
  const sent = page.waitForRequest(url);
  await validate.press("Enter");
  const conditional = JSON.parse((await sent).postDataJSON().text);
  assert.deepEqual(conditional.nodes.classify.routes, { clear: "verify", flagged: "review", late: "escalate" });
  await field("Node 2").fill("audit");
  release();
  await page.waitForFunction(() => !document.querySelector(".routes .primary").disabled);
  assert.match(await status.innerText(), /changed/);
  assert.ok(await review.isDisabled());
  await page.route(url, route => route.abort(), { times: 1 });
  await validate.press("Enter");
  await status.getByText(/Try again/).waitFor();
  assert.ok(await review.isDisabled());
  await validate.press("Enter");
  await status.getByText(/Valid workflow/).waitFor();
  assert.ok(await review.isEnabled());

  await button("Remove path 3").press("Enter");
  await view.getByRole("combobox", { name: "Routing pattern" }).selectOption("parallel");
  assert.ok(await review.isDisabled());
  await field("Join node").fill("audit");
  await validate.press("Enter");
  assert.equal(await field("Join node").getAttribute("aria-invalid"), "true");
  await field("Join node").fill("finish");
  const fork = page.waitForRequest(url);
  await validate.press("Enter");
  const graph = JSON.parse((await fork).postDataJSON().text);
  assert.deepEqual(graph.nodes.classify, { fork: ["verify", "audit"], join: "finish" });
  assert.deepEqual(graph.nodes.finish, { next: "__end__" });
  await status.getByText(/Valid workflow/).waitFor();
  await review.press("Enter");
}
