import type { Assessment, Report, Span, Status, Trace, Workflow } from "./trace-types.js";
import { roles } from "./types.js";

const limit = 50;
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;

function validDuration(ms: number | null): boolean {
  return ms !== null && Number.isFinite(ms) && ms >= 0 && ms <= Number.MAX_SAFE_INTEGER;
}

// Construct fresh records so extra properties on evaluator results never reach a download.
function project(
  workflow: Workflow,
  status: Status,
  result?: Assessment,
): Assessment | undefined {
  if (status === "failed" || status === "timeout" || status === "cancelled") {
    return result === undefined ? { grade: "unscored", spans: [] } : undefined;
  }
  if (!result) return;
  const { grade, spans } = result;
  if (!Array.isArray(spans)) return;
  if (workflow === "classification") {
    if (status !== "ok" && status !== "review") return;
    if (grade !== "unscored" || spans.length !== 1 || !spans[0]) return;
    const span = spans[0];
    const { agent, durationMs } = span;
    if (agent !== "webgpu" && agent !== "wasm") return;
    if (span.grade !== grade || durationMs !== null) return;
    return { grade, spans: [{ agent, grade, durationMs }] };
  }

  if (status !== "ok" && !(workflow === "comparison" && status === "miss")) return;
  const expected = workflow === "comparison" ? roles : ["sum", "bounds"];
  if (spans.length !== expected.length || (grade !== "pass" && grade !== "mismatch")) return;
  const clean: Span[] = [];
  for (let i = 0; i < expected.length; i++) {
    const span = spans[i];
    if (!span) return;
    const { agent, grade: check, durationMs } = span;
    if (agent !== expected[i] || (check !== "pass" && check !== "mismatch")) return;
    if (workflow === "comparison" ? !validDuration(durationMs) : durationMs !== null) return;
    clean.push({ agent, grade: check, durationMs });
  }
  // A wrong winner can fail a comparison even when each role passed.
  const mismatch = clean.some((span) => span.grade === "mismatch");
  if (mismatch ? grade === "pass" : workflow === "summary" && grade === "mismatch") return;
  return { grade, spans: clean };
}

export class History {
  #traces: Trace[] = [];
  #generation = 0;

  begin(workflow: Workflow): (status: Status, assessment?: Assessment, runId?: string) => void {
    const generation = this.#generation;
    const startedMs = Date.now();
    const start = performance.now();
    let settled = false;
    return (status, assessment, runId) => {
      if (settled || generation !== this.#generation) return;
      settled = true;
      const durationMs = performance.now() - start;
      if (!validDuration(durationMs) || !Number.isSafeInteger(startedMs) || startedMs < 0)
        return;
      if (workflow !== "comparison" && workflow !== "summary" && workflow !== "classification")
        return;
      if (runId !== undefined) {
        if (workflow !== "comparison" || (status !== "ok" && status !== "miss")) return;
        if (typeof runId !== "string" || !uuid.test(runId)) return;
      }
      const result = project(workflow, status, assessment);
      if (!result) return;
      const id = runId ?? crypto.randomUUID();
      this.#traces.unshift({ id, workflow, status, startedMs, durationMs, ...result });
      if (this.#traces.length > limit) this.#traces.pop();
    };
  }

  clear(): void {
    this.#generation++;
    this.#traces.length = 0;
  }

  snapshot(): Report {
    const traces = structuredClone(this.#traces);
    const times = traces.map((trace) => trace.durationMs).sort((a, b) => a - b);
    const rank = (p: number) => times[Math.ceil(p * times.length) - 1] ?? null;
    return {
      version: 1,
      producer: "maple-web",
      traces,
      metrics: {
        total: traces.length,
        failures: traces.filter(({ status }) => status === "failed" || status === "timeout")
          .length,
        cancelled: traces.filter(({ status }) => status === "cancelled").length,
        evaluated: traces.filter(({ grade }) => grade !== "unscored").length,
        mismatches: traces.filter(({ grade }) => grade === "mismatch").length,
        p50Ms: rank(0.5),
        p95Ms: rank(0.95),
      },
    };
  }
}
