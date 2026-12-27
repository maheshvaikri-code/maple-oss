// Use only the native lab's quarantined synthetic notification.
import assert from "node:assert/strict";

const button = (p, name) => p.getByRole("button", { name, exact: true });
const sample = p => p.waitForResponse(r =>
  r.url().endsWith("/api/control") && r.request().postData() === "{}");

async function decide(p, label, op) {
  const trigger = button(p, label);
  await trigger.press("Enter");
  const modal = p.getByRole("dialog");
  await modal.waitFor();
  assert.match(await modal.innerText(), /east/);
  await p.keyboard.press("Escape");
  await modal.waitFor({ state: "hidden" });
  assert.ok(await trigger.evaluate(el => el === document.activeElement));
  await trigger.press("Enter");
  const command = p.waitForResponse(r =>
    r.url().endsWith("/api/control") && r.request().postDataJSON().op === op);
  const result = sample(p);
  await button(modal, "Confirm").press("Enter");
  assert.equal((await command).status(), 200);
  const response = await result;
  assert.equal(response.status(), 200);
  return (await response.json()).delivery;
}

export async function walkDelivery(a, r, shots) {
  const request = button(a, "Request retry");
  await request.scrollIntoViewIfNeeded();
  if (shots) await a.screenshot({ path: shots + "/delivery.png" });
  const pending = await decide(a, "Request retry", "requeue");
  assert.equal(pending.counts.dead, 1);
  assert.ok(pending.dead[0].pending.id);
  assert.equal(await button(a, "Approve retry").count(), 0);
  const update = sample(r);
  await button(r, "Refresh").click();
  assert.equal((await update).status(), 200);
  const approve = button(r, "Approve retry");
  await approve.waitFor();
  await r.setViewportSize({ width: 390, height: 900 });
  await approve.scrollIntoViewIfNeeded();
  assert.ok(await r.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  if (shots) await r.screenshot({ path: shots + "/delivery-mobile.png" });
  const reviewed = await decide(r, "Approve retry", "allow");
  assert.equal(reviewed.counts.dead, 0);
  assert.equal(reviewed.counts.queued, 1);
  await r.setViewportSize({ width: 1440, height: 940 });
  console.log("Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.");
}
