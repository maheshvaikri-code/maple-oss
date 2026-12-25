import test from "node:test";
import assert from "node:assert/strict";
import {
  address,
  parseRequest,
  taskFor,
  readTask,
  resultFor,
  readResult,
} from "../dist/protocol.js";
const offer = { name: "Paper", cents: 400, days: 2, approved: true };
const input = { offers: [offer], budgetCents: 500, maxDays: 5 };
test("structured mailbox routing and ASCII only", () => {
  assert.deepEqual(address("research#AROORA.AI"), { name: "research", domain: "aroora.ai" });
  for (const item of ["A#a.co", "a#b", "a#-b.co", "a#K.co", "x#d.co\n", "a#d.co#e", "a||b.co"])
    assert.throws(() => address(item));
});
test("reject invalid or ambiguous inputs before dispatch", () => {
  for (const offers of [
    [],
    Array(33).fill(offer),
    Array(1),
    [offer, { ...offer, name: "paper" }],
    [{ ...offer, days: 1.2 }],
    [{ ...offer, approved: 1 }],
    [{ ...offer, name: "x\n" }],
    [{ ...offer, cents: 1e12 }],
    [{ ...offer, extra: 1 }],
  ]) {
    assert.throws(() => parseRequest({ ...input, offers }));
  }
  assert.throws(() => parseRequest({ ...input, maxDays: NaN }));
  const copy = parseRequest(input);
  copy.offers[0].name = "changed";
  assert.equal(offer.name, "Paper");
});
test("bind task and result to the worker, parent and workflow", () => {
  const task = taskFor("cost", input, crypto.randomUUID());
  const result = resultFor(task, [true]);
  assert.deepEqual(readTask("cost", structuredClone(task)), task);
  assert.deepEqual(readResult(task, structuredClone(result)), result);
  assert.throws(() => readTask("policy", task));
  assert.throws(() => resultFor(task, []));
  assert.throws(() => readResult(taskFor("cost", input, crypto.randomUUID()), result));
  for (const change of [
    (x) => (x.header.messageId = task.header.messageId),
    (x) => (x.header.timestamp = "2026-02-30T00:00:00Z"),
    (x) => (x.metadata.mailbox.from.domain = "bad.org"),
    (x) => (x.metadata.correlationId = "wrong"),
    (x) => (x.payload.packet.contextId = crypto.randomUUID()),
    (x) => (x.payload.packet.data = [1]),
    (x) => (x.payload.extra = 1),
  ]) {
    const modified = structuredClone(result);
    change(modified);
    assert.throws(() => readResult(task, modified));
  }
});

test("the worker role set is immutable for JavaScript clients", async () => {
  const { roles } = await import("../dist/types.js");
  assert.ok(Object.isFrozen(roles));
});
