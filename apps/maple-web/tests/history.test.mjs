import test from "node:test";
import assert from "node:assert/strict";
import { History } from "../dist/history.js";

const id = "12345678-1234-4123-8abc-123456789abc";
const comparison = () => ({
  grade: "pass",
  spans: ["cost", "delivery", "policy"].map((agent) => ({
    agent,
    grade: "pass",
    durationMs: 1.5,
  })),
});
const classification = (agent) => ({
  grade: "unscored",
  spans: [{ agent, grade: "unscored", durationMs: null }],
});
const summary = {
  grade: "mismatch",
  spans: [
    { agent: "sum", grade: "pass", durationMs: null },
    { agent: "bounds", grade: "mismatch", durationMs: null },
  ],
};

test("invalid categories, correlation, grade and span combinations leave no trace", () => {
  const history = new History();
  for (const [workflow, status, assessment, runId] of [
    ["private", "failed"],
    ["summary", "private"],
    ["comparison", "ok"],
    ["comparison", "ok", comparison(), id.replace("4123", "1123")],
    ["comparison", "ok", comparison(), "private"],
    ["comparison", "failed", undefined, id],
    ["comparison", "timeout", comparison()],
    ["summary", "ok", summary, id],
    ["summary", "miss", summary],
    ["summary", "ok", { ...summary, grade: "pass" }],
    ["summary", "ok", comparison()],
    ["classification", "ok", classification("private")],
    ["classification", "miss", classification("wasm")],
    ["classification", "review", { ...classification("wasm"), grade: "pass" }],
    ["comparison", "ok", { grade: "pass", spans: Array(3) }],
  ])
    history.begin(workflow)(status, assessment, runId);
  for (const change of [
    { agent: "delivery" },
    { grade: "private" },
    { grade: "unscored" },
    ...[null, NaN, Infinity, -1, "private"].map((durationMs) => ({ durationMs })),
  ]) {
    const assessment = comparison();
    Object.assign(assessment.spans[0], change);
    history.begin("comparison")("ok", assessment);
  }
  assert.deepEqual(history.snapshot(), new History().snapshot());
});

test("snapshot isolates inputs, strips payloads, correlates misses and counts only scored checks", () => {
  const history = new History();
  const result = comparison();
  result.payload = "private";
  result.spans[0].secret = "private";
  history.begin("comparison")("miss", result, id);
  result.spans[0].agent = "private";
  history.begin("summary")("ok", summary);
  history.begin("classification")("review", classification("webgpu"));
  history.begin("classification")("ok", classification("wasm"));
  history.begin("comparison")("ok", { ...comparison(), grade: "mismatch" });
  const report = history.snapshot();
  assert.equal(report.metrics.evaluated, 3);
  assert.equal(report.metrics.mismatches, 2);
  assert.equal(new Set(report.traces.map((trace) => trace.id)).size, 5);
  assert.equal(report.traces.at(-1).id, id);
  assert.deepEqual(report.traces.at(-1).spans, comparison().spans);
  report.traces[0].spans[0].agent = "private";
  assert.ok(!JSON.stringify(history.snapshot()).includes("private"));
});

test("clear invalidates pending work and settlement order wins exactly once", () => {
  const history = new History();
  const stale = history.begin("comparison");
  history.begin("summary")("timeout");
  history.clear();
  const first = history.begin("comparison");
  history.begin("summary")("cancelled");
  first("failed");
  stale("timeout");
  first("cancelled");
  assert.deepEqual(
    history.snapshot().traces.map((trace) => trace.status),
    ["failed", "cancelled"],
  );
});

test("nearest ranks include all terminal durations in the latest 50 completions", (t) => {
  const history = new History();
  assert.equal(history.snapshot().metrics.p50Ms, null);
  assert.equal(history.snapshot().metrics.p95Ms, null);
  let now = 0;
  t.mock.method(performance, "now", () => now);
  t.mock.method(Date, "now", () => 123);
  history.begin("classification")("cancelled");
  for (let i = 1; i <= 50; i++) {
    const finish = history.begin("summary");
    now += i;
    if (i === 50) finish("ok", summary);
    else finish(i === 1 ? "cancelled" : i === 2 ? "timeout" : "failed");
  }
  const { metrics, traces } = history.snapshot();
  assert.deepEqual(metrics, {
    total: 50,
    failures: 48,
    cancelled: 1,
    evaluated: 1,
    mismatches: 1,
    p50Ms: 25,
    p95Ms: 48,
  });
  assert.equal(traces[0].startedMs, 123);
  assert.equal(traces[0].durationMs, 50);
  assert.equal(traces.at(-1).durationMs, 1);
});
