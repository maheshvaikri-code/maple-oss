import assert from "node:assert/strict";

export async function verifyActions({ page, popup }) {
  const proposed = popup.locator("#amount");
  const days = popup.locator("#deadline");
  const preview = popup.locator("#preview");
  const confirm = popup.locator("#apply");
  const cancel = popup.locator("#deny");
  const receipt = popup.locator("#receipt");
  const limits = () =>
    page.evaluate(() =>
      ["budget", "maxDays"].map((id) => document.getElementById(id).valueAsNumber),
    );
  const suppliers = () =>
    page.locator("tbody input").evaluateAll((items) => items.map((i) => [i.value, i.checked]));
  const original = await suppliers();
  const data = await page.context().storageState({ indexedDB: true });
  async function propose(amount = "4500.25", deadline = "12") {
    await proposed.fill(amount);
    await days.fill(deadline);
    await preview.press("Enter");
    await confirm.waitFor({ state: "visible" });
  }
  async function outcome(expected) {
    await receipt.filter({ hasText: expected }).waitFor();
    const record = JSON.parse(await receipt.textContent());
    assert.deepEqual(Object.keys(record).sort(), ["at", "digest", "id", "outcome"]);
    assert.equal(record.outcome, expected);
    assert.match(record.digest, /^[a-f0-9]{64}$/);
    assert.ok(await confirm.isHidden());
  }
  await propose();
  assert.match(await popup.innerText("#proposal"), /Apex Industrial/);
  assert.deepEqual(await limits(), [5000, 7]);
  await confirm.evaluate((el) => el.click());
  assert.ok(await confirm.isVisible());
  await cancel.press("Enter");
  await outcome("cancelled");
  assert.deepEqual(await limits(), [5000, 7]);

  await propose();
  await proposed.fill("4501");
  assert.ok(await confirm.isHidden());
  await propose();
  await page.evaluate(() => {
    document.querySelector("#approved1").checked = false;
  });
  await confirm.press("Enter");
  await outcome("refused");
  assert.deepEqual(await limits(), [5000, 7]);
  await page.evaluate(() => {
    document.querySelector("#approved1").checked = true;
  });

  await propose();
  await page.evaluate(() => history.replaceState(null, "", "/#elsewhere"));
  await confirm.press("Enter");
  await outcome("refused");
  await page.evaluate(() => history.replaceState(null, "", "/"));
  assert.deepEqual(await limits(), [5000, 7]);

  await propose();
  await page.evaluate(() => {
    const marker = document.createElement("meta");
    marker.name = "maple-gateway";
    document.head.append(marker);
  });
  await confirm.press("Enter");
  await outcome("refused");
  await page.locator('meta[name="maple-gateway"]').evaluate((el) => el.remove());

  await propose();
  await page.evaluate(() => {
    document.querySelector("#maple-offers").dataset.runId = crypto.randomUUID();
  });
  await confirm.press("Enter");
  await outcome("refused");
  assert.deepEqual(await limits(), [5000, 7]);

  await propose();
  await popup.evaluate(() => {
    const now = Date.now;
    Date.now = () => now() + 31000;
  });
  await confirm.press("Enter");
  await outcome("expired");
  assert.deepEqual(await limits(), [5000, 7]);
  await popup.reload();

  await propose();
  // Close the popup while the browser is still resolving the active tab.
  await popup.evaluate(() => {
    const query = chrome.tabs.query.bind(chrome.tabs);
    chrome.tabs.query = async (options) => {
      const tabs = await query(options);
      window.dispatchEvent(new PageTransitionEvent("pagehide"));
      return tabs;
    };
    window.dispatches = 0;
    chrome.scripting.executeScript = async () => {
      window.dispatches++;
      return [];
    };
  });
  await confirm.press("Enter");
  await popup.waitForFunction(() => document.querySelector("#amount").value === "");
  assert.ok(await preview.isEnabled());
  assert.equal(await popup.evaluate(() => window.dispatches), 0);
  await popup.reload();
  await propose();
  const oldRun = await page.getAttribute("#maple-offers", "data-run-id");
  await page.reload();
  await page.locator("#winner").filter({ hasText: "Northstar Supply" }).waitFor();
  // Even an identical snapshot and run cannot authorize a different document.
  await page.locator("#maple-offers").evaluate((el, id) => (el.dataset.runId = id), oldRun);
  await confirm.press("Enter");
  await outcome("unknown");
  assert.deepEqual(await limits(), [5000, 7]);

  await propose();
  const run = await page.getAttribute("#maple-offers", "data-run-id");
  const requests = [];
  page.context().on("request", (req) => requests.push(req.url()));
  const workerUrls = [];
  page.on("worker", (worker) => workerUrls.push(worker.url()));
  await confirm.press("Enter");
  await outcome("verified");
  assert.notEqual(await page.getAttribute("#maple-offers", "data-run-id"), run);
  assert.equal(await page.innerText("#winner"), "Apex Industrial");
  assert.deepEqual(await limits(), [4500.25, 12]);
  assert.deepEqual(await suppliers(), original);
  assert.equal(workerUrls.length, 3);
  assert.deepEqual(await page.context().storageState({ indexedDB: true }), data);
  await confirm.evaluate((el) => el.click());
  assert.equal(workerUrls.length, 3);
  // Suppress the post-commit response to test uncertain delivery. Never resubmit.
  await propose("3000", "2");
  await popup.evaluate(() => {
    const original = chrome.scripting.executeScript;
    chrome.scripting.executeScript = async (details) => {
      const value = await original.call(chrome.scripting, details);
      if (details.target.documentIds) throw new Error("Lost response");
      return value;
    };
  });
  await confirm.press("Enter");
  await outcome("unknown");
  await page.locator("#winner").filter({ hasText: "No match" }).waitFor();
  assert.equal(workerUrls.length, 6);
  assert.deepEqual(await suppliers(), original);
  assert.deepEqual(await page.context().storageState({ indexedDB: true }), data);
  // No requests apart from the two explicit three-worker reruns.
  assert.ok(requests.every((url) => url.startsWith("http://127.0.0.1:4173/dist/")));

  console.log(
    "Chrome actions passed: trusted confirmation, stale and changed data, navigation, expiry, document replacement, gateway guard, denied, verified, ambiguous result, no resubmission.",
  );
}
