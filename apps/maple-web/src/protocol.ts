/** Closed local subset of maple.mailbox/0.1. These IDs are not authentication. */
import { roles, type Address, type Envelope, type Request, type Role } from "./types.js";

const domain = "browser.local";
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
function check(ok: unknown): asserts ok {
  if (!ok) throw new TypeError("Invalid MAPLE Web input");
}
function record(value: unknown, keys?: string[]): Record<string, unknown> {
  check(typeof value === "object" && value !== null && !Array.isArray(value));
  if (keys) {
    check(
      Object.keys(value).length === keys.length && keys.every((k) => Object.hasOwn(value, k)),
    );
  }
  return value as Record<string, unknown>;
}
function bounded(value: unknown, max: number): number {
  check(typeof value === "number" && Number.isInteger(value) && value >= 1 && value <= max);
  return value;
}
function id(value: unknown): string {
  check(typeof value === "string" && value.length === 36 && uuid.test(value));
  return value;
}
export function address(text: string): Address {
  check(typeof text === "string" && text.length <= 302 && /^[!-~]+$/.test(text));
  const [name, host, extra] = text.split("#");
  check(extra === undefined && /^[a-z][a-z0-9._-]{0,47}$/.test(name));
  check(host && host.length <= 253 && host.includes("."));
  check(
    host.split(".").every((label) => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(label)),
  );
  return { name, domain: host.toLowerCase() };
}
export function parseRequest(value: unknown): Request {
  const input = record(value, ["offers", "budgetCents", "maxDays"]);
  const items = input.offers;
  check(Array.isArray(items) && items.length >= 1 && items.length <= 32);
  const names = new Set<string>();
  const offers = Array.from(items, (item) => {
    const { name, cents, days, approved } = record(item, ["name", "cents", "days", "approved"]);
    check(typeof name === "string" && /^[ -~]{1,64}$/.test(name) && name === name.trim());
    check(!names.has(name.toLowerCase()) && typeof approved === "boolean");
    names.add(name.toLowerCase());
    return { name, cents: bounded(cents, 100000000), days: bounded(days, 365), approved };
  });
  return {
    offers,
    budgetCents: bounded(input.budgetCents, 100000000),
    maxDays: bounded(input.maxDays, 365),
  };
}

function envelope<T>(
  role: Role,
  data: T,
  runId: string,
  parent?: string,
  messageId = String(crypto.randomUUID()),
  timestamp = new Date().toISOString().slice(0, 19) + "Z",
): Envelope<T> {
  check(roles.includes(role) && messageId !== parent);
  check(
    typeof timestamp === "string" &&
      /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(timestamp) &&
      !timestamp.startsWith("0000") &&
      Number.isFinite(Date.parse(timestamp)) &&
      new Date(timestamp).toISOString().slice(0, 19) + "Z" === timestamp,
  );
  const sender = parent ? role : "coordinator";
  const receiver = parent ? "coordinator" : role;
  return {
    header: {
      messageId: id(messageId),
      timestamp,
      sender,
      receiver,
      priority: "MEDIUM",
      messageType: parent ? "TASK_RESULT" : "TASK_REQUEST",
    },
    payload: {
      subject: role,
      body: parent ? "Check complete" : "Check offers",
      packet: { contextId: id(runId), version: 1, data },
    },
    metadata: {
      mailbox: {
        profile: "maple.mailbox/0.1",
        from: { name: sender, domain },
        to: { name: receiver, domain },
        ...(parent ? { inReplyTo: { origin: domain, messageId: id(parent) } } : {}),
      },
      ...(parent ? { correlationId: parent } : {}),
    },
  };
}
export function taskFor(role: Role, input: Request, runId: string): Envelope<Request> {
  return envelope(role, parseRequest(input), runId);
}

// Validate the complete closed shape against a fresh typed value. Traverse only
// expected fields, so unknown, cyclic or deeply nested extras are never followed.
function match(actual: unknown, expected: unknown): void {
  if (Array.isArray(expected)) {
    check(
      Array.isArray(actual) &&
        actual.length === expected.length &&
        Object.keys(actual).length === expected.length,
    );
    expected.forEach((element, i) => match(actual[i], element));
  } else if (expected && typeof expected === "object") {
    const obj = record(actual, Object.keys(expected));
    for (const [key, item] of Object.entries(expected)) match(obj[key], item);
  } else check(actual === expected);
}
function parts(value: unknown) {
  const obj = record(value);
  const header = record(obj.header);
  const packet = record(record(obj.payload).packet);
  const timestamp = header.timestamp;
  check(typeof timestamp === "string");
  return { messageId: id(header.messageId), timestamp, packet };
}
export function readTask(role: Role, value: unknown): Envelope<Request> {
  const { messageId, timestamp, packet } = parts(value);
  const result = envelope(
    role,
    parseRequest(packet.data),
    id(packet.contextId),
    undefined,
    messageId,
    timestamp,
  );
  match(value, result);
  return result;
}
function response(
  task: Envelope<Request>,
  passed: unknown,
  messageId?: string,
  timestamp?: string,
) {
  const role = roles.find((item) => item === task.header.receiver);
  check(role);
  const source = readTask(role, task);
  check(Array.isArray(passed) && passed.length === source.payload.packet.data.offers.length);
  const values = Array.from(passed, (value: unknown) => {
    check(typeof value === "boolean");
    return value;
  });
  return envelope(
    role,
    values,
    source.payload.packet.contextId,
    source.header.messageId,
    messageId,
    timestamp,
  );
}
export function resultFor(task: Envelope<Request>, passed: boolean[]): Envelope<boolean[]> {
  return response(task, passed);
}
export function readResult(task: Envelope<Request>, value: unknown): Envelope<boolean[]> {
  const { messageId, timestamp, packet } = parts(value);
  const result = response(task, packet.data, messageId, timestamp);
  match(value, result);
  return result;
}
