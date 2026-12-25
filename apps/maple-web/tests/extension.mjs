import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { verifyActions } from "./actions.mjs";
import { chromium } from "playwright";

const demo = "http://127.0.0.1:4173/";
const path = fileURLToPath(new URL("../dist/extension", import.meta.url));
const manifest = JSON.parse(await readFile(path + "/manifest.json", "utf8"));
assert.equal(manifest.manifest_version, 3);
assert.deepEqual(manifest.permissions, ["activeTab", "scripting"]);
for (const key of [
  "host_permissions",
  "optional_permissions",
  "optional_host_permissions",
  "background",
  "content_scripts",
  "externally_connectable",
]) {
  assert.equal(Object.hasOwn(manifest, key), false);
}

const context = await chromium.launchPersistentContext("", {
  channel: "chromium",
  headless: true,
  args: [
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    "--enable-unsafe-extension-debugging",
    "--disable-extensions-except=" + path,
    "--load-extension=" + path,
  ],
});
try {
  context.setDefaultTimeout(5000);
  const [page] = context.pages();
  await page.goto(demo);
  await page.locator("#winner").filter({ hasText: "Northstar Supply" }).waitFor();
  const source = page.locator("script#maple-offers");
  const snapshot = await source.textContent();
  const cdp = await context.browser().newBrowserCDPSession();
  const { extensions } = await cdp.send("Extensions.getExtensions");
  const { id } = extensions.find((item) => item.name === manifest.name && item.enabled);
  const { targetInfos } = await cdp.send("Target.getTargets", { filter: [{ type: "tab" }] });
  const { targetId } = targetInfos.find((item) => item.url === demo);

  // Grant activeTab via the toolbar. Playwright exposes native popups as "other"
  // targets, so drive the packaged popup in a second tab with the demo active.
  const popup = await context.newPage();
  await popup.goto("chrome-extension://" + id + "/" + manifest.action.default_popup);
  await page.bringToFront();
  const requests = [];
  context.on("request", (req) => requests.push(req.url()));
  const rows = popup.locator("li");
  const button = popup.getByRole("button", { name: "Read demo offers" });
  const status = popup.getByRole("status");
  const read = async (message) => {
    await button.press("Enter");
    await status.filter({ hasText: message }).waitFor();
    await popup.locator('button[aria-disabled="false"]').waitFor();
  };
  assert.equal(await rows.count(), 0);
  assert.equal(await status.textContent(), "");
  await read("Open the local MAPLE demo");
  assert.equal(await rows.count(), 0);
  await cdp.send("Extensions.triggerAction", { id, targetId });
  const before = await page.content();
  await read("Sorted by price");
  assert.deepEqual(await rows.locator("b").allTextContents(), [
    "Apex Industrial",
    "Northstar Supply",
    "Harbor Goods",
  ]);
  assert.match(await rows.first().innerText(), /\$3,950\.00 · 9 days · Approved/);
  assert.equal(await page.content(), before);

  await page.evaluate(() => {
    const marker = document.createElement("meta");
    marker.name = "maple-gateway";
    marker.content = "enabled";
    document.head.append(marker);
  });
  await read("No snapshot");
  assert.equal(await rows.count(), 0);
  await page.locator('meta[name="maple-gateway"]').evaluate((el) => el.remove());
  await page.fill("#name0", "Changed");
  await read("No snapshot");
  assert.equal(await rows.count(), 0);
  const setSource = (value) =>
    source.evaluate((node, text) => {
      node.textContent = text;
    }, value);
  for (const bad of [
    "{",
    "[]",
    snapshot.replace('"name"', '"secret":1,"name"'),
    snapshot.replace('"days"', '"days":0,"days"'),
  ]) {
    await setSource(bad);
    await read("Couldn’t verify");
    assert.equal(await rows.count(), 0);
  }
  await setSource("a".repeat(16385));
  await read("No snapshot");
  await setSource(snapshot.replace("Northstar Supply", "<img src=bad>"));
  await read("Sorted by price");
  assert.equal(await rows.nth(1).locator("b").textContent(), "<img src=bad>");
  assert.equal(await popup.locator("img").count(), 0);
  for (const address of ["/#other", "/?other", "/other"]) {
    await page.evaluate((url) => history.replaceState(null, "", url), address);
    await read("Open the local MAPLE demo");
    assert.equal(await rows.count(), 0);
  }
  // Simulate a stalled browser API after all real extension interactions.
  await popup.evaluate(() => {
    chrome.tabs.query = () => new Promise(() => {});
  });
  await button.press("Enter");
  await status.filter({ hasText: "too long" }).waitFor({ timeout: 8000 });
  assert.equal(await button.getAttribute("aria-disabled"), "false");
  assert.deepEqual(requests, []);
  console.log(
    "MV3 passed: toolbar grant, keyboard read, unchanged demo, reset, invalid data, safe text, exact URL, no requests",
  );
  await popup.reload();
  await page.goto(demo);
  await page.bringToFront();
  await page.locator("#winner").filter({ hasText: "Northstar Supply" }).waitFor();
  await cdp.send("Extensions.triggerAction", { id, targetId });
  await verifyActions({ page, popup });
} finally {
  await context.close();
}
