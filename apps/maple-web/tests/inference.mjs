import assert from "node:assert/strict";
import { chromium } from "playwright";
import { start } from "../serve.mjs";

const server = await start(0);
const origin = "http://127.0.0.1:" + server.address().port;
let browser;
try {
  browser = await chromium.launch({ channel: "chrome" });
  const page = await browser.newPage({ viewport: { width: 360, height: 720 } });
  const violations = [];
  page.on("request", (req) => {
    if (new URL(req.url()).origin !== origin || ["fetch", "xhr"].includes(req.resourceType()))
      violations.push(req.resourceType());
  });
  page.on("pageerror", (e) => violations.push(e.message));
  await page.goto(origin + "/desk");
  const report = await page.evaluate(async () => {
    const { classifyTicket, linearScores } = await import("/dist/sdk.js");
    const weights = [
        [1.5, -2, 0],
        [2, 1, 1],
      ],
      features = [1, 2, -3];
    const original = [...features];
    const pending = linearScores(weights, original, { backend: "wasm" });
    original[0] = 7;
    const snapshot = await pending;
    const wasm = await linearScores(weights, features, { backend: "wasm" });
    const auto = await linearScores(weights, features);
    const controller = new AbortController();
    controller.abort();
    const bad = await Promise.allSettled([
      linearScores([[1]], features),
      linearScores(weights, features, { backend: "cloud" }),
      classifyTicket(""),
      classifyTicket("reset password", { signal: controller.signal }),
    ]);
    const labels = [];
    for (const text of [
      "Invoice charged twice",
      "Reset password",
      "Track package",
      "password refund",
      "a completely foreign subject",
    ])
      labels.push((await classifyTicket(text, { backend: "wasm" })).label);
    const adapter = await navigator.gpu?.requestAdapter();
    const gpu = adapter ? await linearScores(weights, features, { backend: "webgpu" }) : null;
    const gpuLabel = adapter
      ? (await classifyTicket("Reset password", { backend: "webgpu" })).label
      : null;
    return { snapshot, gpuLabel, wasm, auto, labels, gpu, errors: bad.map((v) => v.status) };
  });
  assert.deepEqual(report.wasm, { backend: "wasm", scores: [-2.5, 1] });
  assert.deepEqual(report.snapshot, report.wasm);
  if (report.gpu) assert.equal(report.gpuLabel, "access");
  assert.deepEqual(report.errors, Array(4).fill("rejected"));
  assert.deepEqual(report.labels, ["billing", "access", "delivery", "uncertain", "uncertain"]);
  assert.deepEqual(report.auto.scores, report.wasm.scores);
  if (report.gpu)
    assert.deepEqual(report.gpu, { backend: "webgpu", scores: report.wasm.scores });
  console.log("Chrome automatic backend", report.auto.backend, "WebGPU parity", !!report.gpu);
  await page.selectOption("#backend", "wasm");
  await page.fill("#ticket", "Track package");
  await page.click("#classify");
  await page
    .locator("#prediction")
    .filter({ hasText: /delivery/i })
    .waitFor({ timeout: 6000 });
  await page.fill("#ticket", "reset password");
  assert.doesNotMatch(await page.innerText("#prediction"), /delivery/i);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.route(origin + "/dist/gpu.js", (route) =>
    route.fulfill({
      contentType: "text/javascript",
      body: "export async function gpuScores(){throw new Error('device unavailable')}",
    }),
  );
  const fallback = await page.evaluate(async () => {
    const { classifyTicket } = await import("/dist/sdk.js");
    const { backend, label } = await classifyTicket("reset password");
    const [explicit] = await Promise.allSettled([
      classifyTicket("reset password", { backend: "webgpu" }),
    ]);
    return [backend, label, explicit.status];
  });
  assert.deepEqual(fallback, ["wasm", "access", "rejected"]);
  assert.deepEqual(violations, []);
  for (const path of ["/desk", "/dist/inference-worker.js", "/dist/wasm.js"]) {
    const policy = (await fetch(origin + path)).headers.get("content-security-policy");
    assert.equal(policy.includes("'wasm-unsafe-eval'"), path === "/dist/inference-worker.js");
    assert.ok(policy.includes("connect-src 'none'") && !policy.includes("'unsafe-eval'"));
  }
  console.log(
    "Chrome passed local model, abstention, cancellation, worker CSP and no network calls beyond local assets.",
  );
} finally {
  await browser?.close();
  server.close();
}
