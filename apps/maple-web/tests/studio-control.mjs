// Run against two separate managed accounts in the disposable native Studio lab.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { walkDelivery } from "./studio-delivery.mjs";
import { fitWindow } from "./design-capture.mjs";

const button = (p, name) => p.getByRole("button", { name, exact: true });
const path = "**/api/control";
const sample = (p) => p.waitForResponse((r) => r.url().endsWith("/api/control") && r.request().postData() === "{}");

async function visit(p) {
  const result = sample(p);
  await button(p, "Control Center").press("Enter");
  const reply = await result;
  assert.equal(reply.status(), 200);
  await p.getByRole("heading", {name:"Cluster comparison"}).waitFor();
  return reply.json();
}

async function confirm(p, name) {
  await button(p, name).press("Enter");
  const dialog = p.getByRole("dialog");
  await dialog.waitFor();
  const command = p.waitForResponse(r => r.url().endsWith("/api/control") && r.request().postData() !== "{}");
  const result = sample(p);
  await button(dialog, "Confirm").press("Enter");
  assert.equal((await command).status(), 200);
  const updated = await result;
  assert.equal(updated.status(), 200);
  const local = (await updated.json()).clusters[0];
  if (name === "Request pause") assert.ok(local.pending);
  else assert.ok(local.muted_until > 0);
}

const scheduler = p => p.getByRole("region", { name: "Job scheduler" });

async function changeAdmission(p, label, op, version) {
  const trigger = button(scheduler(p), label);
  await trigger.press("Enter");
  const dialog = p.getByRole("dialog");
  await dialog.waitFor();
  await p.keyboard.press("Escape");
  await dialog.waitFor({ state: "hidden" });
  assert.ok(await trigger.evaluate(el => el === document.activeElement));
  await trigger.press("Enter");
  const command = p.waitForResponse(r =>
    r.url().endsWith("/api/control") && r.request().postDataJSON().op === op);
  const result = sample(p);
  await button(dialog, "Confirm").press("Enter");
  const response = await command;
  assert.equal(response.status(), 200);
  assert.deepEqual(response.request().postDataJSON(), { op, version });
  const report = (await (await result).json()).scheduler;
  assert.equal(report.version, version + 1);
  assert.equal(report.queued, 3);
  await p.locator("#control[aria-busy]").waitFor({ state: "hidden" });
  assert.ok(await scheduler(p).evaluate(el => el === document.activeElement));
  return report;
}

async function walkScheduler(a, r, initial, shots) {
  let report = initial;
  assert.equal(report.paused, false);
  assert.equal(report.pending, null);
  assert.equal(report.queued, 3);
  assert.deepEqual(await scheduler(a).locator("dd").allTextContents(), ["3", "0", "0", "0", "0"]);
  assert.equal(await scheduler(r).getByRole("button").count(), 0);
  for (const [action, decision] of [["pause", "Reject"], ["pause", "Approve"], ["resume", "Approve"]]) {
    const before = report.paused;
    const requested = await changeAdmission(a, "Request scheduler " + action, "pool_request", report.version);
    assert.equal(requested.pending, action);
    assert.equal(requested.paused, before);
    assert.equal(await scheduler(a).getByRole("button").count(), 0);
    await button(r, "Refresh").click();
    const label = decision + " " + action;
    await button(scheduler(r), label).waitFor();
    assert.equal(await scheduler(r).getByRole("button").count(), 2);
    if (decision === "Approve" && action === "pause") {
      await r.setViewportSize({ width: 390, height: 900 });
      await scheduler(r).scrollIntoViewIfNeeded();
      assert.ok(await r.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      if (shots) await r.screenshot({ path: shots + "/scheduler-review.png" });
    }
    report = await changeAdmission(r, label, "pool_" + decision.toLowerCase(), requested.version);
    assert.equal(report.pending, null);
    assert.equal(report.paused, decision === "Approve" ? !before : before);
    await button(a, "Refresh").click();
    await button(scheduler(a), report.paused ? "Request scheduler resume" : "Request scheduler pause").waitFor();
    await scheduler(a).getByText(report.paused ? "Admission paused" : "Admission open").waitFor();
  }
  await r.setViewportSize({ width: 1440, height: 940 });
  console.log("Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.");
}

export async function walkControl(a, r, shots) {
  const initial = await visit(a);
  assert.deepEqual(initial.clusters.map(c => c.name), ["east", "west"]);
  const [east, west] = initial.clusters;
  assert.equal(east.latest.tokens, "6120");
  assert.equal(west.latest.active, 4);
  assert.equal(west.latest.tokens, null);
  assert.equal(east.metrics.availability_bp, 10000);
  assert.ok(east.metrics.missing > 0);
  assert.ok(!/test-only-secret|supplier-screening-01/.test(JSON.stringify(initial)));
  assert.ok(await a.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches));
  for (const colorScheme of ["light", "dark"]) {
    await a.emulateMedia({colorScheme});
    await a.waitForFunction(t => document.documentElement.dataset.theme === t, colorScheme);
    for (const [width, zoom] of [[1440,1],[1280,1],[390,1],[1280,2]]) {
      await a.setViewportSize({width,height:1024});
      await a.evaluate(z => {document.documentElement.style.zoom = z; window.scrollTo(0,0);}, zoom);
      assert.ok(await a.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      if (shots) {
        await fitWindow(a);
        await a.screenshot({path: shots + "/control-" + colorScheme + "-" + width + "-" + zoom + ".png"});
        await scheduler(a).scrollIntoViewIfNeeded();
        await a.screenshot({path: shots + "/scheduler-" + colorScheme + "-" + width + "-" + zoom + ".png"});
      }
    }
  }
  await a.evaluate(() => document.documentElement.style.zoom = "1");
  await a.setViewportSize({width:1440,height:1024});
  const pause = button(a, "Request pause");
  await pause.press("Enter");
  await a.keyboard.press("Escape");
  await a.getByRole("dialog").waitFor({state:"hidden"});
  assert.ok(await pause.evaluate(el => el === document.activeElement));
  // Age only the peer. A successful sample can contain a stale remote reading.
  const aged = structuredClone(initial);
  aged.clusters[1].latest.at = aged.at - 120001;
  await a.route(path, req => req.fulfill({json:aged}), {times:1});
  await button(a,"Refresh").click();
  const comparison = a.getByRole("table",{name:"Cluster comparison"});
  await comparison.getByRole("row").filter({hasText:"west"}).getByText(/Stale/).first().waitFor();
  assert.equal(await comparison.getByRole("row").filter({hasText:"east"}).getByText(/Stale/).count(),0);
  await a.route(path, req => req.fulfill({status:503,json:{}}), {times:1});
  await button(a, "Refresh").click();
  await a.getByText(/previous sample is shown/).waitFor();
  const retry = sample(a);
  await button(a, "Retry").click();
  assert.equal((await retry).status(), 200);
  await a.locator("#control[aria-busy]").waitFor({state:"hidden"});
  await a.getByText(/previous sample is shown/).waitFor({state:"hidden"});
  await confirm(a,"Request pause");
  await a.getByText(/Pending review/).waitFor();
  const review = await visit(r);
  assert.equal(review.role, "reviewer");
  assert.ok(review.clusters[0].pending.id);
  await confirm(r,"Approve");
  await r.getByText(/Warning reminders paused until/).waitFor();
  await button(a,"Refresh").click();
  await a.getByText(/Warning reminders paused until/).waitFor();
  const download = a.waitForEvent("download");
  await button(a,"Download JSON").click();
  const file = await download;
  assert.equal(file.suggestedFilename(),"maple-notifications.json");
  const entries = JSON.parse(await readFile(await file.path(),"utf8"));
  assert.ok(entries.some(row => row.code === "observe.errors" && row.cluster === "east"));
  assert.equal(new Set(entries.map(row => row.id)).size,entries.length);
  await walkScheduler(a, r, initial.scheduler, shots);
  await walkDelivery(a, r, shots);
  for (const p of [a,r]) {
    await button(p,"Overview").click();
    await p.getByRole("heading",{name:"Overview",exact:true}).waitFor();
  }
  console.log("Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.");
}
