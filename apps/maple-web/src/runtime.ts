import { parseRequest, readResult, taskFor } from "./protocol.js";
import { roles, type Check, type Options, type Request, type Run } from "./types.js";

const maxComparisons = 4;
let active = 0;

function select({ offers }: Request, checks: Check[]): number | null {
  let best: number | null = null;
  for (const [index, offer] of offers.entries()) {
    if (!checks.every((check) => check.passed[index])) continue;
    if (
      best === null ||
      offer.cents < offers[best].cents ||
      (offer.cents === offers[best].cents && offer.days < offers[best].days)
    ) {
      best = index;
    }
  }
  return best;
}

/**
 * Compare a snapshot locally. Up to four comparisons may run per module.
 * Reject on invalid input, overload, cancellation, timeout or worker failure.
 * Progress is synchronous and receives independent copies of the verdicts.
 */
export async function compare(input: Request, options: Options = {}): Promise<Run> {
  const { signal, timeoutMs = 5000, onCheck } = options;
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 30000) {
    throw new RangeError("Timeout must be an integer from 1 to 30000 ms");
  }
  signal?.throwIfAborted();
  const request = parseRequest(input);
  const id = crypto.randomUUID();
  const startedMs = Date.now();
  const start = performance.now();
  const workers: Worker[] = [];
  let timer: number | undefined;
  let abort: (() => void) | undefined;

  if (active >= maxComparisons) throw new Error("Comparison workers are busy");
  active++;
  try {
    const checks = await new Promise<Check[]>((resolve, reject) => {
      const results: Check[] = [];
      let remaining = roles.length;
      const expire = () => reject(new DOMException("Comparison timed out", "TimeoutError"));
      timer = setTimeout(expire, timeoutMs);
      abort = () => reject(signal?.reason);
      signal?.addEventListener("abort", abort, { once: true });

      for (const [index, role] of roles.entries()) {
        const task = taskFor(role, request, id);
        const launched = performance.now();
        const worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
        workers.push(worker);
        worker.onerror = worker.onmessageerror = () =>
          reject(new Error(role + " worker failed"));
        worker.onmessage = (event: MessageEvent<unknown>) => {
          worker.onmessage = null;
          try {
            signal?.throwIfAborted();
            if (performance.now() - start >= timeoutMs) return expire();
            const result = readResult(task, event.data);
            const passed = result.payload.packet.data;
            const durationMs = performance.now() - launched;
            results[index] = { role, passed, durationMs, task, result };
            onCheck?.(role, passed.slice());
            if (--remaining === 0) resolve(results);
          } catch (error) {
            reject(error);
          }
        };
        worker.postMessage({ role, task });
      }
    });
    signal?.throwIfAborted();
    const durationMs = performance.now() - start;
    if (durationMs >= timeoutMs) throw new DOMException("Comparison timed out", "TimeoutError");
    return { id, startedMs, durationMs, checks, winner: select(request, checks) };
  } finally {
    active--;
    clearTimeout(timer);
    if (abort) signal?.removeEventListener("abort", abort);
    for (const worker of workers) {
      worker.onmessage = worker.onerror = worker.onmessageerror = null;
      worker.terminate();
    }
  }
}
