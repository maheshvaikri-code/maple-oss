import { studioPage } from "./studio-page.mjs";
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
  await (await studioPage(p, "Infrastructure")).press("Enter");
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

const lifecycle = p => p.getByRole("region", { name: "Agent lifecycle" });

async function changeAdmission(p, label, op, version) {
  const key = op.startsWith("life_") ? "lifecycle" : "scheduler";
  const panel = key === "lifecycle" ? lifecycle(p) : scheduler(p);
  const trigger = button(panel, label);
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
  const report = (await (await result).json())[key];
  assert.equal(report.version, version + 1);
  assert.equal(report.queued, 3);
  await p.locator("#control[aria-busy]").waitFor({ state: "hidden" });
  assert.ok(await panel.evaluate(el => el === document.activeElement));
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

async function refreshLifecycle(p) {
  const result = sample(p);
  await button(p, "Refresh").click();
  const report = (await (await result).json()).lifecycle;
  await p.locator("#control[aria-busy]").waitFor({ state: "hidden" });
  return report;
}

async function walkLifecycle(a, r, initial, review, shots) {
  let report = initial;
  assert.equal(report.generation, 1);
  assert.equal(report.staged, true);
  assert.equal(report.revoked, false);
  assert.equal(report.paused, false);
  assert.deepEqual(await lifecycle(a).locator("dd").allTextContents(), ["3", "0", "0", "0"]);
  assert.equal(await lifecycle(r).getByRole("button").count(), 0);

  // Exercise display-only edge states without changing the lab clock.
  const history = r.getByRole("table", { name: "Administrative events" });
  for (const events of [[], [{ action: "expire_pause", at: review.at, version: 2 }]]) {
    const json = { ...review, lifecycle: { ...initial, events } };
    await r.route(path, route => route.fulfill({ json }), { times: 1 });
    await refreshLifecycle(r);
    if (events.length) await history.getByText(/Job pause request expired/).waitFor();
    else await lifecycle(r).getByText("No administrative events yet.").waitFor();
    assert.equal(await lifecycle(r).getByRole("button").count(), 0);
  }

  await button(lifecycle(a), "Request job pause").press("Enter");
  await a.route(path, route => route.fulfill({ status: 503, json: {} }), { times: 1 });
  await button(a.getByRole("dialog"), "Confirm").press("Enter");
  await a.getByText(/Refresh and check Agent lifecycle/).waitFor();
  assert.deepEqual(await refreshLifecycle(a), initial);

  for (const [action, subject, decision] of [
    ["pause", "job pause", "Reject"],
    ["pause", "job pause", "Approve"],
    ["resume", "job resumption", "Approve"],
    ["revoke", "credential revocation", "Approve"],
    ["rotate", "credential rotation", "Approve"],
  ]) {
    const requested = await changeAdmission(a, "Request " + subject, "life_" + action, report.version);
    assert.equal(requested.pending, action);
    assert.equal(requested.events[0].action, "request_" + action);
    for (const key of ["paused", "revoked", "staged", "generation"]) assert.equal(requested[key], report[key]);
    assert.equal(await lifecycle(a).getByRole("button").count(), 0);
    assert.deepEqual(await refreshLifecycle(r), requested);
    assert.equal(await lifecycle(r).getByRole("button").count(), 2);
    if (action === "revoke") {
      await r.setViewportSize({ width: 390, height: 900 });
      await button(lifecycle(r), "Approve " + subject).scrollIntoViewIfNeeded();
      assert.ok(await r.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      if (shots) await r.screenshot({ path: shots + "/lifecycle-review.png" });
    }
    const op = decision.toLowerCase();
    report = await changeAdmission(r, decision + " " + subject, "life_" + op, requested.version);
    assert.equal(report.pending, null);
    assert.equal(report.events[0].action, op + "_" + action);
    assert.equal(report.paused, action === "pause" && decision === "Approve");
    assert.equal(report.revoked, action === "revoke");
    assert.equal(report.generation, action === "rotate" ? 2 : 1);
    assert.equal(report.staged, action !== "rotate");
    assert.deepEqual(await refreshLifecycle(a), report);
    for (const page of [a, r]) {
      const events = lifecycle(page).getByRole("table", { name: "Administrative events" });
      assert.match(await events.locator("tbody tr").first().innerText(), new RegExp(subject + (op === "approve" ? " approved" : " rejected"), "i"));
      assert.equal(await events.locator("tbody tr").count(), report.events.length);
    }
  }
  assert.equal(await button(lifecycle(a), "Request credential rotation").count(), 0);
  for (const event of report.events) assert.deepEqual(Object.keys(event).sort(), ["action", "at", "version"]);
  assert.doesNotMatch(JSON.stringify(report), /[0-9a-f]{32}/);
  await r.setViewportSize({ width: 1440, height: 940 });
  console.log("Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.");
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
        await lifecycle(a).scrollIntoViewIfNeeded();
        await a.screenshot({path: shots + "/lifecycle-" + colorScheme + "-" + width + "-" + zoom + ".png"});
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
  await walkLifecycle(a, r, initial.lifecycle, review, shots);
  for (const p of [a,r]) {
    await (await studioPage(p, "Overview")).click();
    await p.getByRole("heading",{name:"Overview",exact:true}).waitFor();
  }
  console.log("Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.");
}
