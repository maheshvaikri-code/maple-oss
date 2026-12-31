/** Same-origin client for the private Studio lab. Never persist session handles. */
export type Context = {
  topic: "access" | "billing" | "delivery";
  units: number;
};

export class FleetError extends Error {
  constructor(readonly status: number) {
    super(status ? "Fleet request rejected" : "Fleet response unavailable");
  }
}

function check(valid: unknown): asserts valid {
  if (!valid) throw new FleetError(0);
}
function record(value: unknown): Record<string, unknown> {
  check(value !== null && typeof value === "object" && !Array.isArray(value));
  return value as Record<string, unknown>;
}
function text(value: unknown) {
  check(typeof value === "string" && value.length > 0);
  return value;
}
function count(value: unknown) {
  check(typeof value === "number" && Number.isSafeInteger(value) && value >= 0);
  return value;
}
function array<T>(value: unknown, parse: (v: unknown) => T): T[] {
  check(Array.isArray(value));
  return value.map(parse);
}
function nullable(value: unknown) {
  return value === null ? null : text(value);
}
function summary(value: unknown) {
  const run = record(value);
  const status = text(run.status);
  check(
    [
      "queued",
      "running",
      "completed",
      "failed",
      "interrupted",
      "pending",
    ].includes(status),
  );
  return {
    id: text(run.id),
    workflow: text(run.workflow),
    actor: text(run.actor),
    status,
    digest: nullable(run.digest),
    worker: nullable(run.worker),
    parent: nullable(run.parent),
    tokens: count(run.tokens),
  };
}
function snapshot(value: unknown) {
  const s = record(value),
    m = record(s.metrics),
    context = record(s.context);
  const role = text(s.role);
  check(role === "runner" || role === "operator" || role === "reviewer");
  if (Object.keys(context).length) {
    check(["billing", "access", "delivery"].includes(text(context.topic)));
    check(count(context.units) >= 1 && count(context.units) <= 20);
  }
  return {
    tenant: text(s.tenant),
    actor: text(s.actor),
    role,
    context: context as Partial<Context>,
    runs: array(s.runs, summary),
    workers: array(s.workers, (v) => {
      const w = record(v);
      check(typeof w.paused === "boolean" && typeof w.stale === "boolean");
      return {
        worker: text(w.worker),
        heartbeat: text(w.heartbeat),
        paused: w.paused, stale: w.stale,
        revision: count(w.revision),
      };
    }),
    metrics: {
      completed: count(m.completed),
      failed: count(m.failed),
      passed: count(m.passed),
      tokens: count(m.tokens),
    },
    skills: array(s.skills, (v) => {
      const skill = record(v);
      return {
        name: text(skill.name),
        revision: text(skill.revision),
        budget: count(skill.budget),
      };
    }),
    audit: array(s.audit, (v) => {
      const event = record(v);
      check(event.tenant === s.tenant);
      return {
        tenant: text(event.tenant),
        actor: text(event.actor),
        action: text(event.action),
        target: nullable(event.target),
        revision: event.revision===null ? null : count(event.revision),
        outcome: text(event.outcome),
        at: text(event.at),
      };
    }),
  };
}
function acknowledged(value: unknown) {
  check(record(value).ok === true);
  return { ok: true } as const;
}

async function post(action: string, body: object, token?: string) {
  try {
    const response = await fetch("/api/" + action, {
      method: "POST",
      mode: "same-origin",
      // WebKit otherwise sends Origin: null on no-referrer POSTs.
      referrerPolicy: "same-origin",
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new FleetError(response.status);
    return record(await response.json());
  } catch (error) {
    if (error instanceof FleetError) throw error;
    throw new FleetError(0);
  }
}

/** Exchange a single-use lab assertion. Reuse mutation keys only for the same intent. */
export async function signIn(assertion: string) {
  let token = text((await post("exchange", { assertion })).token);
  check(/^[a-f0-9]{64}$/.test(token));
  async function request(action: string, body: object) {
    if (!token) throw new FleetError(401);
    try {
      return await post(action, body, token);
    } catch (error) {
      if (
        error instanceof FleetError &&
        (error.status === 401 ||
          (action === "snapshot" && error.status === 403))
      )
        token = "";
      throw error;
    }
  }
  return Object.freeze({
    snapshot: async () => snapshot(await request("snapshot", {})),
    events: async () => array((await request("events", {})).events, record),
    dispatch: async (worker: string, paused: boolean, revision: number) =>
      acknowledged(await request("dispatch", { worker, paused, revision })),
    async get(id: string) {
      const data = await request("get", { id });
      check(data.id === id);
      const decision = data.decision === null ? null : record(data.decision);
      if (decision) check(typeof decision.approved === "boolean");
      return {
        ...summary(data),
        decision: decision && {
          actor: text(decision.actor),
          approved: decision.approved,
          digest: text(decision.digest),
        },
        frames: array(data.frames, record),
        branchable: array(data.branchable, count),
        rerunnable: array(data.rerunnable, count),
      };
    },
    submit: async (workflow: string, context: Context, key: string) =>
      summary(await request("submit", { workflow, context, key })),
    decide: async (
      id: string,
      digest: string,
      approved: boolean,
      key: string,
    ) => summary(await request("decide", { id, digest, approved, key })),
    branch: async (
      id: string,
      digest: string,
      index: number,
      changes: Context | Record<string, never>,
      key: string,
    ) => summary(await request("branch", { id, digest, index, changes, key })),
    revoke: async (actor: string) =>
      acknowledged(await request("revoke", { actor })),
    async logout() {
      try {
        return acknowledged(await request("logout", {}));
      } finally {
        token = "";
      }
    },
  });
}
