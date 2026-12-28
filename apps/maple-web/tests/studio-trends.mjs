import assert from "node:assert/strict";

export async function walkTrends(page) {
  const view = page.locator("#workbench");
  const table = view.getByRole("table", {name: "Observe trends and coverage"});
  await table.waitFor();
  assert.equal(await table.locator("tbody tr").count(), 13);
  const agent = view.getByLabel("Agent ID", {exact: true});
  const workflow = view.getByLabel("Workflow ID", {exact: true});
  const range = view.getByLabel("Time range");
  const submit = view.getByRole("button", {name: "Apply filters"});
  await range.selectOption("7d");
  await agent.fill("Atlas");
  await workflow.fill("supplier-screening");
  await submit.press("Enter");
  await table.waitFor();
  assert.equal(await table.locator("tbody tr").count(), 8);
  const total = table.locator("tbody tr").first();
  assert.match(await total.innerText(), /2,760/);
  assert.match(await total.innerText(), /3,480,000/);
  await view.getByLabel("Chart metric").selectOption("cost_nusd");
  await view.getByText(/Cost \(nanoUSD\) · 0 to 3,480,000/).waitFor();
  await workflow.fill("evaluation");
  await workflow.press("Enter");
  await view.getByText(/No matching events/).waitFor();
  assert.equal(await table.count(), 0);
  await agent.fill("");
  await workflow.fill("");
  await range.selectOption("1h");
  await submit.press("Enter");
  await table.waitFor();
  assert.equal(await table.locator("tbody tr").count(), 13);
}
