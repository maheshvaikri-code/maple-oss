// Exercise the real sidebar, including collapsed groups and mobile disclosure.
export async function studioPage(page, name) {
  const nav = page.locator(".studio-tree");
  await nav.waitFor();
  const menu = nav.locator(".tree-toggle");
  if (
    (await menu.isVisible()) &&
    (await menu.getAttribute("aria-expanded")) === "false"
  )
    await menu.click();
  if (["Workbench", "Capabilities", "Ecosystem"].includes(name))
    return nav.getByRole("button", { name, exact: true });
  const link = nav.locator('a[data-action="page:' + name + '"]');
  const group = link.locator("..");
  if (!(await group.evaluate((el) => el.open)))
    await group.locator("summary").click();
  return link;
}
