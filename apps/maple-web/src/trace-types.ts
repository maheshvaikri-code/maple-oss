export type Workflow = "comparison" | "summary" | "classification";
export type Status = "ok" | "miss" | "review" | "failed" | "cancelled" | "timeout";
export type Grade = "pass" | "mismatch" | "unscored";
export interface Span {
  agent: "cost" | "delivery" | "policy" | "sum" | "bounds" | "webgpu" | "wasm";
  grade: Grade;
  durationMs: number | null;
}
export interface Assessment {
  grade: Grade;
  spans: Span[];
}
export interface Trace extends Assessment {
  id: string;
  workflow: Workflow;
  status: Status;
  startedMs: number;
  durationMs: number;
}
export interface Report {
  version: 1;
  producer: "maple-web";
  traces: Trace[];
  metrics: {
    total: number;
    failures: number; // failed + timeout
    cancelled: number;
    evaluated: number;
    mismatches: number;
    p50Ms: number | null;
    p95Ms: number | null;
  };
}
