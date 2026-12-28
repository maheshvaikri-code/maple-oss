import assert from "node:assert/strict";

export async function walkIncidents(page) {
  const view = page.locator(".incidents");
  const button = name => view.getByRole("button", { name });
  const inspect = button(/^Inspect incident supplier-notice /);
  await inspect.press("Enter");
  await view.getByRole("heading", { name: "Recovery guidance" }).waitFor();
  assert.ok(await view.locator("h2").evaluate(el => el === document.activeElement));
  const text = await view.innerText();
  for (const expected of ["Do not retry", "notify", "Agent Elm", "Generation 1", "Configured node", "No linked case"])
    assert.ok(text.includes(expected), expected);
  await view.locator("summary").press("Enter");
  await view.getByText("Revision 1", { exact: true }).waitFor();
  await button("Back to incidents").press("Enter");
  await inspect.waitFor();
  assert.ok(await inspect.evaluate(el => el === document.activeElement));
  await button(/^Inspect incident purchase-release /).click();
  await view.getByText(/independent approver/).waitFor();
  assert.match(await view.innerText(), /Node link unavailable/);
  assert.equal(await button(/approve|retry/i).count(), 0);
  await button("Back to incidents").click();
  await inspect.waitFor();
}
