type Offer = { cents: number; days: number; approved: boolean };
export type Job =
  | { id: string; kind: "summary"; input: { values: number[] } }
  | {
      id: string;
      kind: "compare";
      input: { budgetCents: number; maxDays: number; offers: Offer[] };
    };
export type Entry = { job: Job; receipt: string | null };
type Row = Entry & { sequence: number };
const capacity = 100;
const maxCents = 100_000_000;
const maxDaysLimit = 365;

function fields(value: unknown, ...names: string[]): asserts value is Record<string, unknown> {
  if (
    !value ||
    typeof value !== "object" ||
    Object.getPrototypeOf(value) !== Object.prototype ||
    Reflect.ownKeys(value).length !== names.length ||
    !names.every((name) => Object.hasOwn(value, name))
  ) {
    throw new TypeError("Invalid outbox fields");
  }
}
function uuid(value: unknown): string {
  if (
    typeof value !== "string" ||
    !/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(value)
  )
    throw new TypeError("Invalid outbox UUIDv4");
  return value;
}
function integer(value: unknown, max: number, min = 1): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < min || value > max)
    throw new TypeError("Invalid outbox quantity");
  return value;
}
function items<T>(value: unknown, max: number, parse: (item: unknown) => T): T[] {
  if (
    !Array.isArray(value) ||
    value.length < 1 ||
    value.length > max ||
    Reflect.ownKeys(value).length !== value.length + 1
  )
    throw new TypeError("Invalid outbox array");
  const result: T[] = [];
  for (let i = 0; i < value.length; i++) {
    if (!Object.hasOwn(value, i)) throw new TypeError("Invalid sparse outbox array");
    result.push(parse(value[i]));
  }
  return result;
}
function offer(value: unknown): Offer {
  fields(value, "cents", "days", "approved");
  const { cents, days, approved } = value;
  if (typeof approved !== "boolean") throw new TypeError("Invalid approval flag");
  return { cents: integer(cents, maxCents), days: integer(days, maxDaysLimit), approved };
}

// Build an owned, canonical snapshot before yielding or touching storage.
function parseJob(value: unknown): Job {
  fields(value, "id", "kind", "input");
  const id = uuid(value.id);
  const { kind, input } = value;
  if (kind === "summary") {
    fields(input, "values");
    return {
      id,
      kind,
      input: { values: items(input.values, 256, (n) => integer(n, 1000000, -1000000)) },
    };
  }
  if (kind !== "compare") throw new TypeError("Invalid outbox job kind");
  fields(input, "budgetCents", "maxDays", "offers");
  return {
    id,
    kind,
    input: {
      budgetCents: integer(input.budgetCents, maxCents),
      maxDays: integer(input.maxDays, maxDaysLimit),
      offers: items(input.offers, 32, offer),
    },
  };
}
function parseRow(value: unknown): Row {
  fields(value, "sequence", "job", "receipt");
  return {
    sequence: integer(value.sequence, Number.MAX_SAFE_INTEGER),
    job: parseJob(value.job),
    receipt: value.receipt === null ? null : uuid(value.receipt),
  };
}
function open(scope: string): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("maple-outbox-" + scope, 1);
    request.onupgradeneeded = () => {
      const jobs = request.result.createObjectStore("jobs", {
        keyPath: "sequence",
        autoIncrement: true,
      });
      jobs.createIndex("id", "job.id", { unique: true });
    };
    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);
  });
}

/**
 * Origin-local queue for one server-provided scope. Use a private profile.
 * Same-origin scripts can read the data. Never pass credentials.
 * IndexedDB serializes writes across tabs. Storage errors propagate.
 */
export class Outbox {
  readonly #scope: string;
  constructor(scope: string) {
    if (typeof scope !== "string" || !/^[0-9a-f]{64}$/.test(scope))
      throw new TypeError("Invalid outbox scope");
    this.#scope = scope;
  }

  // Resolve only on commit. Never await network I/O in a transaction.
  async #transaction<T>(
    mode: IDBTransactionMode,
    read: (store: IDBObjectStore) => IDBRequest<T>,
    apply?: (result: T, store: IDBObjectStore) => void,
  ): Promise<T> {
    const db = await open(this.#scope);
    try {
      return await new Promise<T>((resolve, reject) => {
        const tx = db.transaction("jobs", mode);
        tx.onabort = () => reject(tx.error ?? new Error("Outbox transaction aborted"));
        const store = tx.objectStore("jobs");
        const request = read(store);
        request.onsuccess = () => {
          try {
            apply?.(request.result, store);
          } catch (error) {
            tx.abort();
            reject(error);
          }
        };
        tx.oncomplete = () => resolve(request.result);
      });
    } finally {
      db.close();
    }
  }

  /** Enqueue once. Reject invalid jobs, conflicting IDs or a full queue (100 including receipts). */
  async enqueue(job: Job): Promise<void> {
    const snapshot = parseJob(job);
    await this.#transaction(
      "readwrite",
      (store) => store.getAll(null, capacity + 1),
      (records, store) => {
        const previous = records.map(parseRow).find((row) => row.job.id === snapshot.id);
        if (previous) {
          if (JSON.stringify(previous.job) !== JSON.stringify(snapshot))
            throw new Error("Outbox ID conflict");
          return;
        }
        if (records.length >= capacity) throw new Error("Outbox full");
        store.add({ job: snapshot, receipt: null });
      },
    );
  }

  async #rows(): Promise<Row[]> {
    const records = await this.#transaction("readonly", (store) =>
      store.getAll(null, capacity + 1),
    );
    if (records.length > capacity) throw new Error("Invalid outbox size");
    return records.map(parseRow);
  }

  /** Return detached FIFO snapshots. Invalid stored records stop reads and replay. */
  async list(): Promise<Entry[]> {
    return (await this.#rows()).map(({ job, receipt }) => ({ job, receipt }));
  }

  /** Stop on first failure, leaving unsaved receipts pending. Sender owns auth,
   * timeout and idempotency by job ID. Overlapping syncs can send duplicates. */
  async sync(send: (job: Job) => Promise<{ receipt: string }>): Promise<void> {
    for (const { sequence, job, receipt } of await this.#rows()) {
      if (receipt !== null) continue;
      // Sequence distinguishes a new enqueue even if the caller reuses an ID.
      const current = await this.#transaction("readonly", (store) => store.get(sequence));
      if (current === undefined) continue;
      const row = parseRow(current);
      if (row.receipt !== null || JSON.stringify(row.job) !== JSON.stringify(job)) continue;
      const response = await send(row.job);
      fields(response, "receipt");
      const saved = uuid(response.receipt);
      await this.#transaction(
        "readwrite",
        (store) => store.get(sequence),
        (record, store) => {
          if (record === undefined) return;
          const latest = parseRow(record);
          if (JSON.stringify(latest.job) !== JSON.stringify(job)) return;
          if (latest.receipt !== null) {
            if (latest.receipt !== saved) throw new Error("Outbox receipt conflict");
            return;
          }
          store.put({ ...latest, receipt: saved });
        },
      );
    }
  }

  /** Forget locally if present. Cannot cancel a submission already in flight. */
  async remove(id: string): Promise<void> {
    const key = uuid(id);
    await this.#transaction(
      "readwrite",
      (store) => store.index("id").getKey(key),
      (sequence, store) => {
        if (sequence !== undefined) store.delete(sequence);
      },
    );
  }
}
