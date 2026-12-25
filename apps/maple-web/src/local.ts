import { parseRequest, readResult, readTask } from "./protocol.js";
import { roles, type Request, type Run } from "./types.js";

const store = "checkpoints";
const key = "current";
const openTimeoutMs = 5000;
const endMs = 253402300800000; // Observe v1 excludes year 10000 and later.

function openDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open("maple-web", 1);
    let expired = false;
    const timer = setTimeout(() => {
      expired = true;
      reject(new Error("Checkpoint storage timed out. Close other tabs and retry."));
    }, openTimeoutMs);
    open.onupgradeneeded = () => {
      if (expired) open.transaction?.abort();
      else open.result.createObjectStore(store);
    };
    open.onerror = () => {
      clearTimeout(timer);
      reject(open.error);
    };
    open.onsuccess = () => {
      clearTimeout(timer);
      // IndexedDB cannot cancel a blocked open request.
      if (expired) open.result.close();
      else resolve(open.result);
    };
  });
}

async function transact<T>(
  mode: IDBTransactionMode,
  action: (table: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  const db = await openDatabase();
  try {
    return await new Promise<T>((resolve, reject) => {
      const tx = db.transaction(store, mode);
      tx.onabort = () => reject(tx.error ?? new Error("Checkpoint transaction aborted"));
      const request = action(tx.objectStore(store));
      // A successful put can still be rolled back if the commit exceeds quota.
      tx.oncomplete = () => resolve(request.result);
    });
  } finally {
    db.close();
  }
}

/** Replace the local checkpoint only after validating and detaching its inputs. */
export async function save(request: Request): Promise<void> {
  const record = { version: 1, request: parseRequest(request) };
  await transact("readwrite", (table) => table.put(record, key));
}

/** Return null for absent data. Reject unsupported or malformed checkpoints. */
export async function restore(): Promise<Request | null> {
  const record: unknown = await transact("readonly", (table) => table.get(key));
  if (record === undefined) return null;
  if (
    !record ||
    typeof record !== "object" ||
    Array.isArray(record) ||
    !("version" in record) ||
    record.version !== 1 ||
    !("request" in record) ||
    Object.keys(record).length !== 2 ||
    !Object.hasOwn(record, "request") ||
    !Object.hasOwn(record, "version")
  ) {
    throw new TypeError("Invalid checkpoint. Clear it or save a new one.");
  }
  return parseRequest(record.request);
}

/** Delete only the operator's checkpoint, including an unreadable one. */
export async function clear(): Promise<void> {
  await transact("readwrite", (table) => table.delete(key));
}

function valid(ok: unknown): asserts ok {
  if (!ok) throw new TypeError("Invalid comparison run");
}

function duration(ms: number): number {
  valid(Number.isFinite(ms) && ms >= 0 && ms <= Number.MAX_SAFE_INTEGER);
  return Math.round(ms);
}

/** Project completed comparisons onto Observe v1 metadata without copying payloads. */
export function observations(run: Run): object[] {
  const { id, startedMs, durationMs, checks, winner } = run;
  valid(Number.isInteger(startedMs) && startedMs >= 0 && startedMs < endMs);
  valid(Array.isArray(checks) && checks.length === roles.length);
  const base = {
    version: 1,
    tenant: "local",
    producer: "maple-web",
    workflow: "compare-offers",
    trace_id: id,
    timestamp_ms: startedMs,
  };
  valid(typeof id === "string" && id.length === 36);
  const parent = id + ":workflow";
  let input: string | undefined;
  let eligible: boolean[] = [];
  const agents = roles.map((role, i) => {
    const check = checks[i];
    valid(check.role === role);
    const task = readTask(role, check.task);
    valid(task.payload.packet.contextId === id);
    const data = JSON.stringify(task.payload.packet.data);
    input ??= data;
    valid(data === input);
    const passed = readResult(task, check.result).payload.packet.data;
    valid(
      Array.isArray(check.passed) &&
        passed.length === check.passed.length &&
        passed.every((value, index) => value === check.passed[index]),
    );
    eligible = passed.map((value, index) => value && (i === 0 || eligible[index]));
    return {
      ...base,
      event_id: id + ":" + role,
      parent_id: parent,
      kind: "agent",
      agent: role,
      status: "ok",
      duration_ms: duration(check.durationMs),
    };
  });
  valid(
    winner === null ? !eligible.includes(true) : Number.isInteger(winner) && eligible[winner],
  );
  return [
    {
      ...base,
      event_id: parent,
      kind: "workflow",
      agent: "coordinator",
      status: winner === null ? "miss" : "ok",
      duration_ms: duration(durationMs),
    },
    ...agents,
  ];
}
