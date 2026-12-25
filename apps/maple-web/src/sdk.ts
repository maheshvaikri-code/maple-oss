/** Browser SDK. Only send session handles to the paired portal's own loopback origin. */
import { Outbox, type Job } from "./outbox.js";
export { Outbox, type Job, type Entry } from "./outbox.js";
export { summarize, registerAgent, serveAgent } from "./agents.js";

export type Identity = Readonly<{
  scope: string;
  tenant: string;
  principal: string;
  role: "reader" | "submitter";
}>;
type Summary = { sum: number; min: number; max: number };
export type JobStatus =
  | { state: "queued" | "running" | "failed" | "cancelled"; result: null }
  | { state: "succeeded"; result: Summary | { winner: number | null } };

const hex = /^[0-9a-f]{64}$/;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
function requireValid(ok: unknown): asserts ok {
  if (!ok) throw new TypeError("Invalid platform data");
}
function fields(value: unknown, ...names: string[]): asserts value is Record<string, unknown> {
  requireValid(
    value &&
      typeof value === "object" &&
      !Array.isArray(value) &&
      Object.keys(value).length === names.length &&
      names.every((k) => Object.hasOwn(value, k)),
  );
}
function bounded(v: unknown, limit: number): v is number {
  return typeof v === "number" && Number.isSafeInteger(v) && Math.abs(v) <= limit;
}
function parseStatus(kind: Job["kind"], data: unknown): JobStatus {
  fields(data, "state", "result");
  const { state, result } = data;
  if (
    state === "queued" ||
    state === "running" ||
    state === "failed" ||
    state === "cancelled"
  ) {
    requireValid(result === null);
    return { state, result };
  }
  requireValid(state === "succeeded");
  if (kind === "compare") {
    fields(result, "winner");
    const { winner } = result;
    requireValid(winner === null || (bounded(winner, 31) && winner >= 0));
    return { state, result: { winner } };
  }
  fields(result, "sum", "min", "max");
  const { sum, min, max } = result;
  requireValid(
    bounded(sum, 256000000) && bounded(min, 1000000) && bounded(max, 1000000) && min <= max,
  );
  return { state, result: { sum, min, max } };
}

export class GatewayError extends Error {
  constructor(readonly status: number) {
    super("Gateway request failed (" + status + ")");
  }
}

/** Pair in memory. Disconnect locally with close(). The host owns revocation. */
export async function connect(token: string) {
  requireValid(
    location.protocol === "http:" &&
      location.hostname === "127.0.0.1" &&
      typeof token === "string" &&
      hex.test(token),
  );
  const lifetime = new AbortController();
  async function post(action: string, body: object): Promise<unknown> {
    lifetime.signal.throwIfAborted();
    const response = await fetch(new URL("/api/v1/" + action, location.origin), {
      method: "POST",
      mode: "same-origin",
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
      body: JSON.stringify(body),
      signal: AbortSignal.any([lifetime.signal, AbortSignal.timeout(15000)]),
    });
    if (!response.ok) throw new GatewayError(response.status);
    const length = response.headers.get("content-length");
    requireValid(length && /^\d{1,5}$/.test(length) && Number(length) <= 16384);
    const data: unknown = await response.json();
    requireValid(!JSON.stringify(data).includes(token));
    return data;
  }
  const session = await post("session", {});
  fields(session, "scope", "tenant", "principal", "role");
  const { scope, tenant, principal, role } = session;
  requireValid(
    typeof scope === "string" &&
      hex.test(scope) &&
      typeof tenant === "string" &&
      /^[A-Za-z0-9_-]{1,100}$/.test(tenant) &&
      typeof principal === "string" &&
      /^[a-z_][a-z0-9_]{0,62}$/.test(principal) &&
      (role === "reader" || role === "submitter"),
  );
  const identity: Identity = Object.freeze({ scope, tenant, principal, role });
  const outbox = new Outbox(scope);
  function write() {
    lifetime.signal.throwIfAborted();
    if (role !== "submitter") throw new GatewayError(403);
  }
  return Object.freeze({
    identity,
    async enqueue(job: Job) {
      write();
      await outbox.enqueue(job);
    },
    async list() {
      lifetime.signal.throwIfAborted();
      return outbox.list();
    },
    async remove(id: string) {
      write();
      await outbox.remove(id);
    },
    async sync() {
      write();
      await outbox.sync(async (job) => {
        const response = await post("submit", { scope, ...job });
        fields(response, "receipt");
        const { receipt } = response;
        requireValid(typeof receipt === "string" && uuid.test(receipt));
        return { receipt };
      });
    },
    async status(kind: Job["kind"], receipt: string) {
      requireValid(
        (kind === "compare" || kind === "summary") &&
          typeof receipt === "string" &&
          uuid.test(receipt),
      );
      return parseStatus(kind, await post("status", { scope, kind, receipt }));
    },
    close() {
      lifetime.abort();
      token = "";
    },
  });
}

export type { Backend, InferenceOptions, Prediction } from "./inference.js";
import type { InferenceOptions } from "./inference.js";

// An import itself cannot be cancelled. Stop waiting and never dispatch late work.
async function loadInference({ signal, backend, timeoutMs = 8000 }: InferenceOptions = {}) {
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 30000)
    throw new RangeError("Expected 1–30000 ms");
  signal?.throwIfAborted();
  const deadline = performance.now() + timeoutMs;
  const timeout = () => new DOMException("Inference timed out", "TimeoutError");
  let timer: number | undefined;
  let abort: (() => void) | undefined;
  try {
    const guard = new Promise<never>((_, reject) => {
      timer = setTimeout(() => reject(timeout()), timeoutMs);
      abort = () => reject(signal?.reason);
      signal?.addEventListener("abort", abort, { once: true });
    });
    const api = await Promise.race([import("./inference.js"), guard]);
    signal?.throwIfAborted();
    const remaining = Math.ceil(deadline - performance.now());
    if (remaining < 1) throw timeout();
    return { api, options: { signal, backend, timeoutMs: remaining } };
  } finally {
    clearTimeout(timer);
    if (abort) signal?.removeEventListener("abort", abort);
  }
}

function item<T>(array: T[], index: number): T {
  const field = Object.getOwnPropertyDescriptor(array, index);
  if (!field?.enumerable || !("value" in field))
    throw new TypeError("Expected plain array elements");
  return field.value;
}

function pack(weights: number[][], features: number[]) {
  if (
    !Array.isArray(weights) ||
    weights.length < 2 ||
    weights.length > 8 ||
    !Array.isArray(features) ||
    !features.length ||
    features.length > 128
  )
    throw new TypeError("Invalid shape");
  // Fixed-size copy before loading modules. Encode doubles rather than variable-length JSON numbers.
  const columns = features.length;
  const data = new Float64Array((weights.length + 1) * columns);
  for (let i = 0; i <= weights.length; i++) {
    const row = i === 0 ? features : item(weights, i - 1);
    if (!Array.isArray(row) || row.length !== columns) throw new TypeError("Invalid row");
    for (let j = 0; j < columns; j++) {
      const n = item(row, j);
      if (!Number.isFinite(n) || Math.abs(n) > 100) throw new TypeError("Invalid coefficient");
      data[i * columns + j] = n;
    }
  }
  const packed = btoa(String.fromCharCode(...new Uint8Array(data.buffer)));
  return { packed, columns };
}
/** Fixed local linear inference. Supply 2–8 rows and 1–128 features. */
export async function linearScores(
  weights: number[][],
  features: number[],
  options?: InferenceOptions,
) {
  options?.signal?.throwIfAborted();
  const { packed, columns } = pack(weights, features);
  const model = await loadInference(options);
  return model.api.score(packed, columns, model.options);
}

/** Classify synthetic English tickets locally. No network model or external action. */
export async function classifyTicket(text: string, options?: InferenceOptions) {
  const model = await loadInference(options);
  const { weights, features } = model.api.ticketFeatures(text);
  const { packed, columns } = pack(weights, features);
  const { scores, backend } = await model.api.score(packed, columns, model.options);
  return { model: model.api.MODEL_ID, backend, label: model.api.ticketLabel(scores) };
}
