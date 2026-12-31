/** Data-only network. Slugs start with a letter and are at most 64 characters. */
export interface Network {
  name: string;
  timeoutMs: number;
  maxSteps: number;
  maxTokens: number;
  nodes: Step[];
  output: string;
}
interface Step {
  id: string;
  capability: string;
  after: string[];
  when?: { node: string; equals: string };
}

/** Trusted host code. Honor cancellation and report actual nonnegative token usage. */
export type Handler = (ctx: {
  input: string;
  results: Readonly<Record<string, string>>;
  signal: AbortSignal;
  maxTokens: number;
}) => Promise<{ text: string; tokens: number }>;

/** Metadata only. A started step ends in completed or failed, including on cancellation. */
export interface RunEvent {
  id: string;
  state: "started" | "completed" | "failed" | "skipped";
  durationMs: number;
  tokens: number;
}

function requireValid(condition: unknown): asserts condition {
  if (!condition) throw new TypeError("Invalid network definition");
}

function field(obj: object, key: string): unknown {
  const descriptor = Object.getOwnPropertyDescriptor(obj, key);
  requireValid(descriptor?.enumerable && "value" in descriptor);
  return descriptor.value;
}

// Read own data fields once. Never run getters or follow inherited settings.
function record(value: unknown, keys: string[]): Record<string, unknown> {
  requireValid(typeof value === "object" && value !== null);
  const proto = Object.getPrototypeOf(value);
  requireValid(proto === Object.prototype || proto === null);
  const parsed: Record<string, unknown> = Object.create(null);
  for (const key of Reflect.ownKeys(value)) {
    requireValid(typeof key === "string" && keys.includes(key));
    parsed[key] = field(value, key);
  }
  return parsed;
}

function list<T>(value: unknown, maximum: number, parse: (item: unknown) => T): T[] {
  requireValid(
    Array.isArray(value) &&
      Object.getPrototypeOf(value) === Array.prototype &&
      value.length <= maximum &&
      Reflect.ownKeys(value).length === value.length + 1,
  );
  return Array.from({ length: value.length }, (_, index) =>
    parse(field(value, String(index))),
  );
}

function slug(value: unknown): string {
  requireValid(
    typeof value === "string" &&
      value.length <= 64 &&
      /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(value),
  );
  return value;
}
function limit(value: unknown, max: number): number {
  requireValid(
    typeof value === "number" &&
      Number.isInteger(value) &&
      value >= 1 &&
      value <= max,
  );
  return value;
}
function bounded(value: unknown): value is string {
  return typeof value === "string" && value.length <= 16384;
}
function readStep(value: unknown, nodes: number, text: number): Step {
  const raw = record(value, ["id", "capability", "after", "when"]);
  const after = list(raw.after, nodes, slug);
  requireValid(new Set(after).size === after.length);
  const step: Step = {
    id: slug(raw.id),
    capability: slug(raw.capability),
    after,
  };
  if ("when" in raw) {
    const condition = record(raw.when, ["node", "equals"]);
    const node = slug(condition.node);
    requireValid(after.includes(node) && bounded(condition.equals) && condition.equals.length <= text);
    step.when = { node, equals: condition.equals };
  }
  return step;
}

/** Parse a detached snapshot. Every step must be an ancestor of the sole output or the output itself. */
export function validateNetwork(value: unknown): Network {
  return parseNetwork(value, 16, 16384, 16384);
}

/** Internal Studio limits for locally checkpointed waves. */
export function validateCheckpointNetwork(value: unknown): Network {
  return parseNetwork(value, 64, 65536, 4096);
}

function parseNetwork(value: unknown, steps: number, tokens: number, text: number): Network {
  const raw = record(value, [
    "name",
    "timeoutMs",
    "maxSteps",
    "maxTokens",
    "nodes",
    "output",
  ]);
  const nodes = list(raw.nodes, steps, (item) => readStep(item, steps, text));
  const output = slug(raw.output);
  const index = new Map(nodes.map((step) => [step.id, step]));
  requireValid(nodes.length === index.size);
  const visited = new Set<string>();
  function visit(id: string) {
    if (visited.has(id)) return;
    const step = index.get(id);
    requireValid(step);
    index.delete(id); // Encountering an unfinished ancestor again is a cycle.
    step.after.forEach(visit);
    visited.add(id);
  }
  visit(output);
  requireValid(visited.size === nodes.length);
  return {
    name: slug(raw.name),
    timeoutMs: limit(raw.timeoutMs, 60000),
    maxSteps: limit(raw.maxSteps, steps),
    maxTokens: limit(raw.maxTokens, tokens),
    nodes,
    output,
  };
}

function readResult(value: unknown, maxTokens: number) {
  try {
    const { text, tokens } = record(value, ["text", "tokens"]);
    requireValid(
      bounded(text) &&
        typeof tokens === "number" &&
        Number.isInteger(tokens) &&
        tokens >= 0 &&
        tokens <= maxTokens,
    );
    return { text, tokens };
  } catch {
    throw new Error("Invalid handler result");
  }
}

/**
 * Run ready steps in parallel waves, splitting remaining tokens in declaration order.
 * Skips consume no steps or tokens. Input, results and equality literals are capped
 * at 16,384 UTF-16 code units each. A deadline can stop waiting for pending promises
 * but cannot interrupt synchronous host code. No retries or rollback.
 */
export async function runNetwork(
  value: unknown,
  input: string,
  registry: ReadonlyMap<string, Handler>,
  {
    signal,
    onEvent,
  }: { signal?: AbortSignal; onEvent?: (event: RunEvent) => void } = {},
): Promise<{ output: string; steps: number; tokens: number }> {
  const graph = validateNetwork(value);
  if (!bounded(input)) throw new TypeError("Invalid network input");
  const pending = new Set(
    graph.nodes.map((step) => {
      const handler = registry.get(step.capability);
      if (typeof handler !== "function")
        throw new TypeError("Unknown capability");
      return { ...step, handler };
    }),
  );
  const results = new Map<string, string | undefined>();
  const active = new Map<string, number>();
  let steps = 0;
  let tokens = 0;
  const controller = new AbortController();
  const deadline = performance.now() + graph.timeoutMs;
  const timeout = () =>
    controller.abort(new DOMException("Network timed out", "TimeoutError"));
  const cancel = () => controller.abort();
  const timer = setTimeout(timeout, graph.timeoutMs);
  const interrupted = new Promise<void>((resolve) => {
    controller.signal.addEventListener("abort", () => resolve(), {
      once: true,
    });
  });
  signal?.addEventListener("abort", cancel, { once: true });
  function check() {
    if (signal?.aborted) cancel();
    if (performance.now() >= deadline) timeout();
    controller.signal.throwIfAborted();
  }
  function emit(id: string, state: RunEvent["state"], usage = 0) {
    const start = active.get(id);
    if (state !== "started") active.delete(id);
    onEvent?.({
      id,
      state,
      durationMs:
        start === undefined ? 0 : Math.round(performance.now() - start),
      tokens: usage,
    });
  }

  try {
    while (pending.size) {
      check();
      const ready = [...pending].filter((step) =>
        step.after.every((id) => results.has(id)),
      );
      const wave = ready.filter((step) => {
        pending.delete(step);
        if (!step.when || results.get(step.when.node) === step.when.equals)
          return true;
        results.set(step.id, undefined);
        emit(step.id, "skipped");
        return false;
      });
      if (!wave.length) continue;
      const remaining = graph.maxTokens - tokens;
      if (steps + wave.length > graph.maxSteps || remaining < wave.length)
        throw new Error("Network budget exhausted");
      steps += wave.length;
      const tasks = wave.map(async ({ id, after, handler }, index) => {
        check();
        const maxTokens =
          Math.floor(remaining / wave.length) +
          Number(index < remaining % wave.length);
        const dependencies: Record<string, string> = Object.create(null);
        for (const key of after) {
          const text = results.get(key);
          if (text !== undefined) dependencies[key] = text;
        }
        active.set(id, performance.now());
        emit(id, "started");
        check();
        let response: unknown;
        try {
          response = await handler({
            input,
            results: Object.freeze(dependencies),
            signal: controller.signal,
            maxTokens,
          });
        } catch {
          check();
          throw new Error("Network handler failed");
        }
        check();
        const { text, tokens: used } = readResult(response, maxTokens);
        results.set(id, text);
        tokens += used;
        emit(id, "completed", used);
      });
      await Promise.race([Promise.all(tasks), interrupted]);
      check();
    }
    check();
    const output = results.get(graph.output);
    if (output === undefined) throw new Error("Network output skipped");
    return { output, steps, tokens };
  } catch (error) {
    cancel();
    for (const id of active.keys()) emit(id, "failed");
    throw error;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}
