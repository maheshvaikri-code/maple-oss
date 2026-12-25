const maxWorkers = 8;
const maxBytes = 16 * 1024;
let active = 0;
type Options = { signal?: AbortSignal; timeoutMs?: number };
type Parser<T> = (value: unknown) => T;

function invalid(): never {
  throw new TypeError("Invalid agent data");
}

// Bound traversal before encoding. Reject lossy conversions, sparse arrays and accessors.
export function snapshot(value: unknown): unknown {
  let nodes = 2048;
  let chars = maxBytes;
  function visit(item: unknown, depth: number) {
    if (--nodes < 0 || depth > 16) invalid();
    if (typeof item === "string") {
      if ((chars -= item.length) < 0) invalid();
      return;
    }
    if (item === null || typeof item === "boolean" || Number.isFinite(item)) return;
    if (typeof item !== "object") invalid();
    const array = Array.isArray(item);
    const proto = Object.getPrototypeOf(item);
    if (
      array
        ? proto !== Array.prototype || item.length > nodes
        : proto !== Object.prototype && proto !== null
    )
      invalid();
    const keys = Reflect.ownKeys(item);
    if (array && keys.length !== item.length + 1) invalid();
    for (const [index, key] of keys.entries()) {
      if (array && key === "length") continue;
      if (
        typeof key !== "string" ||
        (chars -= key.length) < 0 ||
        (array && key !== String(index))
      )
        invalid();
      const field = Object.getOwnPropertyDescriptor(item, key);
      if (!field?.enumerable || !("value" in field)) invalid();
      visit(field.value, depth + 1);
    }
  }
  visit(value, 0);
  const wire = JSON.stringify(value);
  if (new TextEncoder().encode(wire).length > maxBytes) invalid();
  return JSON.parse(wire);
}

/**
 * Install in a trusted dedicated module worker. Validate the incoming payload,
 * then compute one bounded JSON result. Exceptions become a generic failure.
 * Example in double.js: serveAgent(parseNumber, n => n * 2).
 */
export function serveAgent<I, O>(
  parseInput: Parser<I>,
  handler: (input: I) => O | Promise<O>,
): void {
  self.onmessage = async (event: MessageEvent<unknown>) => {
    try {
      const value = snapshot(await handler(parseInput(snapshot(event.data))));
      self.postMessage({ ok: true, value });
    } catch {
      // Keep exception details inside the worker.
      self.postMessage({ ok: false });
    }
  };
}

/**
 * Bind a trusted, application-selected same-origin HTTP(S) URL at startup.
 * Never accept a job-supplied URL. Workers have the application's privileges.
 * Example: const double = registerAgent(new URL("./double.js", import.meta.url),
 * parseNumber, parseNumber); await double([2, 3]); // [4, 6]
 *
 * Calls can overlap up to eight active workers per SDK module. Each call starts
 * 1–8 independent tasks and returns results in input order. Parsers validate
 * plain JSON data (16 KiB UTF-8, 2048 values, depth 16 per payload).
 * Invalid data throws TypeError. Overload or worker failure rejects with Error.
 * A timeout (1–30000 ms, default 5000) rejects with TimeoutError, abort with
 * signal.reason. All tasks stop on first failure. No retries or rollback.
 */
export function registerAgent<I, O>(url: URL, parseInput: Parser<I>, parseOutput: Parser<O>) {
  const target = new URL(url.href);
  if (
    !["https:", "http:"].includes(target.protocol) ||
    target.origin !== location.origin ||
    target.username ||
    target.password
  )
    throw new TypeError("Expected a same-origin worker URL");
  return runner(target, parseInput, parseOutput);
}

function runner<I, O>(url: URL, parseInput: Parser<I>, parseOutput: Parser<O>) {
  return async (inputs: I[], { signal, timeoutMs = 5000 }: Options = {}): Promise<O[]> => {
    if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 30000)
      throw new RangeError("Expected 1–30000 ms");
    if (!Array.isArray(inputs) || !inputs.length || inputs.length > maxWorkers) invalid();
    signal?.throwIfAborted();
    const deadline = performance.now() + timeoutMs;
    const tasks = Array.from({ length: inputs.length }, (_, i) =>
      snapshot(parseInput(snapshot(inputs[i]))),
    );
    const workers: Worker[] = [];
    const timeout = () => new DOMException("Agent timed out", "TimeoutError");
    function check() {
      signal?.throwIfAborted();
      if (performance.now() >= deadline) throw timeout();
    }
    check();
    if (active + tasks.length > maxWorkers) throw new Error("Agent workers are busy");
    active += tasks.length;
    let timer: number | undefined;
    let abort: (() => void) | undefined;
    try {
      const results = await new Promise<O[]>((resolve, reject) => {
        const outputs: O[] = [];
        let pending = tasks.length;
        timer = setTimeout(() => reject(timeout()), deadline - performance.now());
        abort = () => reject(signal?.reason);
        signal?.addEventListener("abort", abort, { once: true });
        for (const [index, input] of tasks.entries()) {
          const worker = new Worker(url, { type: "module" });
          workers.push(worker);
          const fail = () => reject(new Error("Agent worker failed"));
          worker.onerror = worker.onmessageerror = fail;
          worker.onmessage = ({ data }: MessageEvent<unknown>) => {
            worker.onmessage = null;
            try {
              check();
              if (!data || typeof data !== "object" || !("ok" in data)) invalid();
              if (data.ok === false) return fail();
              if (data.ok !== true || !("value" in data) || Object.keys(data).length !== 2)
                invalid();
              outputs[index] = parseOutput(snapshot(data.value));
              if (--pending === 0) resolve(outputs);
            } catch (error) {
              reject(error);
            }
          };
          worker.postMessage(input);
        }
      });
      check();
      return results;
    } finally {
      active -= tasks.length;
      clearTimeout(timer);
      if (abort) signal?.removeEventListener("abort", abort);
      for (const worker of workers) {
        worker.onmessage = worker.onerror = worker.onmessageerror = null;
        worker.terminate();
      }
    }
  };
}

type Task = { op: "sum" | "bounds"; values: number[] };
/** Shared schema for the bundled summary worker. */
export function parseSummaryTask(input: unknown): Task {
  if (
    !input ||
    typeof input !== "object" ||
    Object.keys(input).length !== 2 ||
    !("op" in input) ||
    !("values" in input)
  )
    invalid();
  const { op, values } = input;
  if (op !== "sum" && op !== "bounds") invalid();
  if (!Array.isArray(values) || !values.length || values.length > 256) invalid();
  for (const value of values)
    if (!Number.isSafeInteger(value) || Math.abs(value) > 1000000) invalid();
  return { op, values };
}
function parsePart(value: unknown) {
  if (typeof value === "number" && Number.isSafeInteger(value) && Math.abs(value) <= 256000000)
    return value;
  if (
    !value ||
    typeof value !== "object" ||
    !("min" in value) ||
    !("max" in value) ||
    Object.keys(value).length !== 2
  )
    invalid();
  const { min, max } = value;
  if (
    typeof min !== "number" ||
    typeof max !== "number" ||
    !Number.isSafeInteger(min) ||
    !Number.isSafeInteger(max) ||
    min > max ||
    min < -1000000 ||
    max > 1000000
  )
    invalid();
  return { min, max };
}
const summary = runner(
  new URL("./agent-worker.js", import.meta.url),
  parseSummaryTask,
  parsePart,
);

/** Sum and extrema in parallel for 1–256 integers within ±1,000,000.
 * Same cancellation and failure behavior as registerAgent. Example: await summarize([1,2]).
 */
export async function summarize(values: number[], options?: { signal?: AbortSignal }) {
  const [sum, bounds] = await summary(
    [
      { op: "sum", values },
      { op: "bounds", values },
    ],
    options,
  );
  if (typeof sum !== "number" || typeof bounds === "number") invalid();
  return { sum, ...bounds };
}
