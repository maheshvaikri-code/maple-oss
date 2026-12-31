/** Private, origin-local synthetic lab. The host supplies trusted skills and hooks. */
type Handler = (ctx: {
  input: string;
  results: Readonly<Record<string, string>>;
  signal: AbortSignal;
  maxTokens: number;
}) => Promise<{ text: string; tokens: number }>;
type Hook = (stage: "before" | "after", capability: string, text: string) => boolean;
type Step = {
  id: string;
  capability: string;
  after: string[];
  when?: { node: string; equals: string };
};
type Graph = {
  version: 2;
  name: string;
  nodes: Step[];
  output: string;
  maxTokens: number;
  timeoutMs: number;
};
type Frame = { id: string; text: string; tokens: number };
type Snapshot = {
  key: string;
  graph: Graph;
  input: string;
  status: "ready" | "running" | "held" | "complete" | "synced";
  frames: Frame[];
  remote: string | null;
  parent: string | null;
};
const capacity = 100;
function valid(ok: unknown, message = "Invalid continuity data"): asserts ok {
  if (!ok) throw new TypeError(message);
}
function field(value: object, key: string) {
  const d = Object.getOwnPropertyDescriptor(value, key);
  valid(d?.enumerable && "value" in d);
  return d.value as unknown;
}
function record(value: unknown, ...keys: string[]): Record<string, unknown> {
  valid(
    value &&
      typeof value === "object" &&
      [null, Object.prototype].includes(Object.getPrototypeOf(value)),
  );
  const row: Record<string, unknown> = Object.create(null);
  for (const key of Reflect.ownKeys(value)) {
    valid(typeof key === "string" && keys.includes(key));
    row[key] = field(value, key);
  }
  return row;
}
function array<T>(value: unknown, parse: (item: unknown) => T) {
  valid(
    Array.isArray(value) &&
      value.length <= 64 &&
      Reflect.ownKeys(value).length === value.length + 1,
  );
  return Array.from({ length: value.length }, (_, i) => parse(field(value, String(i))));
}
function uuid(value: unknown) {
  valid(
    typeof value === "string" &&
      /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(value),
  );
  return value;
}
function label(value: unknown) {
  valid(typeof value === "string" && /^[a-zA-Z0-9_-]{1,128}$/.test(value));
  return value;
}
function text(value: unknown) {
  valid(typeof value === "string" && value.length <= 4096);
  return value;
}
function integer(value: unknown, max: number, min = 1) {
  valid(typeof value === "number" && Number.isInteger(value) && value >= min && value <= max);
  return value;
}
function parseGraph(value: unknown, skills: ReadonlyMap<string, Handler>): Graph {
  const raw = record(value, "version", "name", "nodes", "output", "maxTokens", "timeoutMs");
  valid(raw.version === 2);
  const nodes = array(raw.nodes, (item): Step => {
    const node = record(item, "id", "capability", "after", "when");
    const after = array(node.after, label);
    valid(new Set(after).size === after.length);
    const step: Step = { id: label(node.id), capability: label(node.capability), after };
    valid(typeof skills.get(step.capability) === "function", "Unknown capability");
    if ("when" in node) {
      const when = record(node.when, "node", "equals");
      step.when = { node: label(when.node), equals: text(when.equals) };
      valid(after.includes(step.when.node));
    }
    return step;
  });
  const output = label(raw.output);
  const index = new Map(nodes.map((step) => [step.id, step]));
  valid(index.size === nodes.length);
  const visited = new Set<string>();
  function visit(id: string) {
    if (visited.has(id)) return;
    const node = index.get(id);
    valid(node, "Missing or cyclic dependency");
    index.delete(id);
    node.after.forEach(visit);
    visited.add(id);
  }
  visit(output);
  valid(visited.size === nodes.length, "Disconnected network");
  return {
    version: 2,
    name: label(raw.name),
    nodes,
    output,
    maxTokens: integer(raw.maxTokens, 65536),
    timeoutMs: integer(raw.timeoutMs, 60000),
  };
}

// Reconstruct only whole committed waves. Recompute skips so they cannot be
// mistaken for an empty string or supplied as a dependency to another skill.
function nextWave({ graph, frames }: Pick<Snapshot, "graph" | "frames">) {
  const results = new Map<string, string | undefined>();
  let remaining = graph.maxTokens;
  let offset = 0;
  while (results.size < graph.nodes.length) {
    const ready = graph.nodes.filter(
      (node) => !results.has(node.id) && node.after.every((key) => results.has(key)),
    );
    const wave = ready.filter(({ id, when }) => {
      if (!when || results.get(when.node) === when.equals) return true;
      results.set(id, undefined);
      return false;
    });
    if (!wave.length) continue;
    const tasks = wave.map((step, i) => ({
      ...step,
      maxTokens: Math.floor(remaining / wave.length) + Number(i < remaining % wave.length),
    }));
    if (offset === frames.length) return { tasks, results };
    for (const { id, maxTokens } of tasks) {
      const frame = frames[offset++];
      valid(frame?.id === id && maxTokens > 0 && frame.tokens <= maxTokens);
      results.set(id, frame.text);
      remaining -= frame.tokens;
    }
  }
  valid(offset === frames.length);
  return { tasks: [], results };
}
function restore(value: unknown, skills: ReadonlyMap<string, Handler>): Snapshot {
  const row = record(value, "key", "graph", "input", "status", "frames", "remote", "parent");
  const graph = parseGraph(row.graph, skills);
  const frames = array(row.frames, (item) => {
    const frame = record(item, "id", "text", "tokens");
    return {
      id: label(frame.id),
      text: text(frame.text),
      tokens: integer(frame.tokens, graph.maxTokens, 0),
    };
  });
  const { results, tasks } = nextWave({ graph, frames });
  const { status } = row;
  if (status === "complete" || status === "synced") valid(results.get(graph.output) !== undefined);
  else valid((status === "ready" || status === "running" || status === "held") && tasks.length > 0);
  valid(status === "synced" || row.remote === null);
  const remote = status === "synced" ? label(row.remote) : null;
  const parent = row.parent === null ? null : uuid(row.parent);
  valid(parent !== row.key);
  return { key: uuid(row.key), graph, input: text(row.input), status, frames, remote, parent };
}
function open(name: string): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(name, 1);
    req.onupgradeneeded = () => req.result.createObjectStore("runs", { keyPath: "key" });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export class Continuity {
  readonly #name: string;
  readonly #skills: ReadonlyMap<string, Handler>;
  readonly #hooks: Hook[];
  constructor(scope: string, skills: ReadonlyMap<string, Handler>, hooks: Hook[] = []) {
    this.#name = "maple-continuity-" + label(scope);
    this.#skills = new Map(skills);
    this.#hooks = [...hooks];
  }
  // Serialize compare-and-write across tabs. No handler or network work
  // can begin until the transaction commits, even under quota pressure.
  async #transaction<T, R>(
    mode: IDBTransactionMode,
    read: (store: IDBObjectStore) => IDBRequest<T>,
    apply: (value: T, store: IDBObjectStore) => R,
  ): Promise<R> {
    const db = await open(this.#name);
    try {
      return await new Promise<R>((resolve, reject) => {
        const tx = db.transaction("runs", mode, { durability: "strict" });
        let result: R;
        tx.onabort = () => reject(tx.error ?? new Error("Continuity transaction aborted"));
        tx.oncomplete = () => resolve(result);
        const store = tx.objectStore("runs");
        const req = read(store);
        req.onsuccess = () => {
          try {
            result = apply(req.result, store);
          } catch (error) {
            tx.abort();
            reject(error);
          }
        };
      });
    } finally {
      db.close();
    }
  }
  async #access(
    key: string,
    change?: (current: Snapshot | undefined, count: number) => Snapshot,
  ): Promise<Snapshot> {
    uuid(key);
    let count: IDBRequest<number> | undefined;
    return this.#transaction(
      change ? "readwrite" : "readonly",
      (store) => {
        if (change) count = store.count();
        return store.get(key);
      },
      (row, store) => {
        const current = row === undefined ? undefined : restore(row, this.#skills);
        const result = change ? change(current, count!.result) : current;
        valid(result && result.key === key, "Run not found");
        if (change && current !== result) store.put(result);
        return result;
      },
    );
  }
  async list(): Promise<Snapshot[]> {
    return this.#transaction(
      "readonly",
      (store) => store.getAll(null, capacity + 1),
      (rows) => {
        valid(rows.length <= capacity);
        return rows.map((row) => restore(row, this.#skills));
      },
    );
  }
  async get(key: string) {
    return this.#access(key);
  }
  async create(key: string, graph: unknown, input: string) {
    return this.#insert(key, parseGraph(graph, this.#skills), text(input), null);
  }
  async #insert(key: string, graph: Graph, input: string, parent: string | null) {
    return this.#access(key, (current, count) => {
      if (current) {
        valid(
          current.parent === parent &&
            current.input === input &&
            JSON.stringify(current.graph) === JSON.stringify(graph),
          "Run key conflict",
        );
        return current;
      }
      valid(count < capacity, "Local run storage is full");
      return { key, graph, input, status: "ready", frames: [], parent, remote: null };
    });
  }
  async branch(key: string, newKey: string) {
    const parent = await this.get(key);
    valid(parent.status === "complete" || parent.status === "synced", "Run is unfinished");
    return this.#insert(newKey, parent.graph, parent.input, key);
  }
  async #replace(previous: Snapshot, change: Partial<Snapshot>) {
    return this.#access(previous.key, (current) => {
      valid(JSON.stringify(current) === JSON.stringify(previous), "Run changed");
      return { ...previous, ...change };
    });
  }
  async advance(key: string) {
    const claim = await this.#access(key, (current) => {
      valid(current?.status === "ready", "Run is not ready");
      return { ...current, status: "running" };
    });
    let frames: Frame[];
    try {
      frames = await this.#execute(claim);
    } catch {
      // Discard unapproved outputs and exceptions, including host secrets.
      return this.#replace(claim, { status: "held" });
    }
    const { tasks, results } = nextWave({ ...claim, frames });
    if (!tasks.length && results.get(claim.graph.output) === undefined)
      return this.#replace(claim, { status: "held" });
    return this.#replace(claim, { frames, status: tasks.length ? "ready" : "complete" });
  }
  async #execute(claim: Snapshot) {
    const { tasks, results } = nextWave(claim);
    const { input, graph } = claim;
    const controller = new AbortController();
    const { signal } = controller;
    const deadline = performance.now() + graph.timeoutMs;
    let timer: number | undefined;

    const check = () => valid(!signal.aborted && performance.now() < deadline, "Turn timed out");
    try {
      valid(
        tasks.every((task) => task.maxTokens > 0),
        "Token budget exhausted",
      );
      for (const { capability } of tasks)
        for (const hook of this.#hooks) valid(hook("before", capability, input) === true);
      const timeout = new Promise<never>((_, reject) => {
        timer = setTimeout(
          () => reject(new Error("Turn timed out")),
          Math.ceil(deadline - performance.now()),
        );
      });
      const wave = tasks.map(async ({ id, after, capability, maxTokens }) => {
        check();
        const deps: Record<string, string> = Object.create(null);
        for (const key of after) {
          const value = results.get(key);
          if (value !== undefined) deps[key] = value;
        }
        const handler = this.#skills.get(capability)!;
        const raw = await handler({ input, results: Object.freeze(deps), signal, maxTokens });
        check();
        const data = record(raw, "text", "tokens");
        const frame = { id, text: text(data.text), tokens: integer(data.tokens, maxTokens, 0) };
        for (const hook of this.#hooks) valid(hook("after", capability, frame.text) === true);
        return frame;
      });
      const frames = await Promise.race([Promise.all(wave), timeout]);
      check();
      return [...claim.frames, ...frames];
    } catch (error) {
      controller.abort();
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }
  /** The host owns transport deadlines and must deduplicate by key after lost replies. */
  async sync(key: string, send: (key: string, input: string, output: string) => Promise<string>) {
    return navigator.locks.request(this.#name + ":" + uuid(key), async () => {
      const current = await this.get(key);
      if (current.status === "synced") return current;
      valid(current.status === "complete", "Run is unfinished");
      const output = current.frames.find((frame) => frame.id === current.graph.output)!;
      const remote = label(await send(key, current.input, output.text));
      return this.#replace(current, { remote, status: "synced" });
    });
  }
}
