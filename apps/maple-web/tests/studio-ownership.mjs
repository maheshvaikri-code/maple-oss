import assert from "node:assert/strict";

export async function walkOwnership(page) {
  const button = name => page.getByRole("button", { name, exact: true });
  const inspect = page.getByLabel("Inspect sample.lookup 1.1.0", { exact: true });
  await inspect.press("Enter");
  const details = page.locator("details[open]").filter({ has: inspect });
  await details.getByText("Owner · lab-connect", { exact: true }).waitFor();
  assert.match(await details.innerText(), /Declared permissions · catalog.read/);
  assert.match(await details.innerText(), /Approved releases in view · 1\.0\.0$/m);
  await button("Add before_tool").press("Enter");
  await button("Add sample.lookup 1.1.0").press("Enter");
  await page.getByText(/sample\.lookup 1\.1\.0 · release not approved/).waitFor();
  await button("Add sample.lookup 1.0.0").press("Enter");
  await page.getByText("Choose one version per plugin.").waitFor();
  await button("Remove sample.lookup 1.1.0").press("Enter");
  await page.getByText(/Ready for review/).waitFor();
  await button("Add after_tool").press("Enter");
  await page.getByText(/after_tool · owner missing, permissions missing/).waitFor();
  await button("Remove after_tool").press("Enter");
  await page.getByText(/Ready for review/).waitFor();
}
