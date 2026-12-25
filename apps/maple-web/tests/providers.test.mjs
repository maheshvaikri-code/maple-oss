import test from "node:test";
import assert from "node:assert/strict";
import { complete, mockModel, readTool } from "../dist/providers.js";

const signal = new AbortController().signal;
const choice = {
  message: { role: "assistant", content: "ok" },
  finish_reason: "stop",
};
const usage = { prompt_tokens: 2, completion_tokens: 1, total_tokens: 3 };
const response = { choices: [choice], usage };

test("reject invalid prompts, budgets and model names before dispatch", async () => {
  let calls = 0;
  const send = async () => {
    calls++;
  };
  for (const [prompt, limit] of [
    [" ", 1],
    ["x".repeat(16385), 1],
    ["x", 0],
    ["x", 16385],
    ["x", 0.5],
  ]) {
    assert.throws(() => mockModel(prompt, limit), TypeError);
    await assert.rejects(
      complete(prompt, "tiny", limit, send, signal),
      TypeError,
    );
  }
  await assert.rejects(
    complete("x", "https://example.org", 1, send, signal),
    TypeError,
  );
  assert.equal(calls, 0);
});
test("mock is deterministic and charges by Unicode code point", () => {
  assert.deepEqual(mockModel("🌳 tree", 7), { text: "Mock: 🌳", tokens: 7 });
  assert.deepEqual(mockModel("x", 16384), { text: "Mock: x", tokens: 7 });
});
test("chat dispatch and total usage", async () => {
  let sent;
  const result = await complete(
    "hello",
    "tiny",
    3,
    async (...args) => {
      sent = args;
      return response;
    },
    signal,
  );
  assert.deepEqual(sent, [
    {
      model: "tiny",
      messages: [{ role: "user", content: "hello" }],
      max_tokens: 3,
    },
    signal,
  ]);
  assert.deepEqual(result, { text: "ok", tokens: 3 });
});
test("reject errors, partial results and invalid accounting", async () => {
  for (const bad of [
    null,
    { error: "private" },
    { choices: [] },
    { choices: [choice, choice] },
    ...[
      { finish_reason: "length" },
      { message: { ...choice.message, tool_calls: [] } },
      { message: { role: "assistant", content: "x".repeat(16385) } },
    ].map((change) => ({ choices: [{ ...choice, ...change }] })),
    ...[
      null,
      { ...usage, prompt_tokens: 1 },
      { ...usage, total_tokens: 4, completion_tokens: 2 },
      { ...usage, completion_tokens: 0, total_tokens: 2 },
      { prompt_tokens: 1.5, completion_tokens: 1.5, total_tokens: 3 },
    ].map((usage) => ({ usage })),
  ]) {
    await assert.rejects(
      complete(
        "x",
        "tiny",
        3,
        async () => bad && { ...response, ...bad },
        signal,
      ),
      TypeError,
    );
  }
  await assert.rejects(
    complete(
      "x",
      "tiny",
      3,
      async () => {
        throw Error("private");
      },
      signal,
    ),
    /^Error: Provider callback failed$/,
  );
});
const init = {
  protocolVersion: "2025-06-18",
  capabilities: { tools: {} },
  serverInfo: { name: "fixture", version: "1" },
};
const schema = {
  type: "object",
  properties: { id: { type: "string" } },
  required: ["id"],
  additionalProperties: false,
};
const tool = {
  name: "lookup",
  annotations: { readOnlyHint: true },
  inputSchema: schema,
};
const result = { content: [{ type: "text", text: "ok" }] };
const allow = async () => true;
function fixture(change = (_body, reply) => reply) {
  const sent = [];
  const send = async (body, signal) => {
    sent.push([body, signal]);
    const reply =
      body.id === undefined
        ? undefined
        : {
            jsonrpc: "2.0",
            id: body.id,
            result: [null, init, { tools: [tool] }, result][body.id],
          };
    return change(body, reply);
  };
  return { sent, send };
}
test("invalid schema, unsafe and ambiguous tools never reach approval or call", async () => {
  for (const tools of [
    [],
    [tool, tool],
    Array(65).fill(tool),
    [{ ...tool, annotations: {} }],
    [{ ...tool, annotations: { readOnlyHint: true, destructiveHint: true } }],
    ...[
      { additionalProperties: true },
      { patternProperties: {} },
      { properties: { id: { type: "number" } } },
      { properties: { id: { type: "string", enum: ["x"] } } },
      { required: ["other"] },
      { required: ["id", "id"] },
    ].map((change) => [{ ...tool, inputSchema: { ...schema, ...change } }]),
  ]) {
    const { sent, send } = fixture(({ id }, reply) =>
      id === 2 ? { ...reply, result: { tools } } : reply,
    );
    let approvals = 0;
    await assert.rejects(
      readTool(
        "lookup",
        { id: "a" },
        send,
        async () => ++approvals === 1,
        signal,
      ),
      TypeError,
    );
    assert.equal(approvals, 0);
    assert.equal(sent.length, 3);
  }
});
test("reject missing, malformed and unlisted arguments", async () => {
  for (const args of [
    {},
    { id: 1 },
    { id: "a", extra: "x" },
    { id: "x".repeat(1025) },
    JSON.parse('{"__proto__":"x","id":"a"}'),
  ]) {
    const { sent, send } = fixture();
    await assert.rejects(
      readTool("lookup", args, send, allow, signal),
      TypeError,
    );
    assert.ok(sent.length <= 3);
  }
});
test("approval binds the exact frozen snapshot and is never cached", async () => {
  const { send, sent } = fixture();
  const args = { id: "a" };
  let approved;
  const call = readTool(
    "lookup",
    args,
    send,
    async (...args) => {
      approved = args;
      return true;
    },
    signal,
  );
  args.id = "b";
  assert.equal(await call, "ok");
  assert.deepEqual(approved, ["lookup", { id: "a" }]);
  assert.ok(Object.isFrozen(approved[1]));
  assert.ok(sent.every(([body, s]) => s === signal && body.jsonrpc === "2.0"));
  assert.deepEqual(
    sent.map(([{ id, method }]) => [id, method]),
    [
      [1, "initialize"],
      [undefined, "notifications/initialized"],
      [2, "tools/list"],
      [3, "tools/call"],
    ],
  );
  assert.deepEqual(sent[3][0].params, {
    name: "lookup",
    arguments: { id: "a" },
  });
  for (const answer of [false, "yes"])
    await assert.rejects(
      readTool("lookup", args, send, async () => answer, signal),
      /denied/,
    );
  assert.equal(sent.filter(([body]) => body.method === "tools/call").length, 1);
});
test("reject malformed RPC envelopes, negotiation, pagination, tool errors and non-text content", async () => {
  for (const [step, change] of [
    [1, { jsonrpc: "1.0" }],
    [1, { result: { ...init, protocolVersion: "old" } }],
    [1, { result: { ...init, capabilities: {} } }],
    [undefined, { error: "notification" }],
    [2, { id: "2" }],
    [2, { result: { tools: [tool], nextCursor: "more" } }],
    [3, { error: { message: "secret" } }],
    [3, { id: 2 }],
    [3, { result: { ...result, isError: true } }],
    [3, { result: { content: [{ type: "image", text: "x" }] } }],
    [3, { result: { content: [{ type: "text", text: "x".repeat(16385) }] } }],
  ]) {
    const { send, sent } = fixture(({ id }, reply) =>
      id === step ? { ...reply, ...change } : reply,
    );
    await assert.rejects(
      readTool("lookup", { id: "a" }, send, allow, signal),
      TypeError,
    );
    assert.equal(sent.at(-1)[0].id, step);
  }
});
test("cancellation blocks dispatch, interrupts hung callbacks and prevents a late grant", async () => {
  const { send, sent } = fixture();
  const controller = new AbortController();
  const aborted = { name: "AbortError" };
  await assert.rejects(
    readTool("lookup", { id: "a" }, send, allow, AbortSignal.abort()),
    aborted,
  );
  assert.equal(sent.length, 0);
  const pending = complete(
    "x",
    "tiny",
    3,
    () => new Promise(() => {}),
    controller.signal,
  );
  controller.abort("private");
  await assert.rejects(pending, aborted);
  const consent = new AbortController();
  await assert.rejects(
    readTool(
      "lookup",
      { id: "a" },
      send,
      async () => {
        consent.abort();
        return true;
      },
      consent.signal,
    ),
    aborted,
  );
  assert.equal(sent.length, 3);
});
test("aborting and throwing synchronously leaves no rejected callback behind", async () => {
  const controller = new AbortController();
  await assert.rejects(
    complete(
      "x",
      "tiny",
      3,
      () => {
        controller.abort();
        throw Error("private");
      },
      controller.signal,
    ),
    { name: "AbortError" },
  );
});

test("mock responses fit the runtime UTF-16 limit without splitting a code point", async () => {
  const { runNetwork } = await import("../dist/network.js");
  const registry = new Map([
    ["mock", async ({ input, maxTokens }) => mockModel(input, maxTokens)],
  ]);
  const plan = {
    version: 1,
    name: "demo",
    nodes: [{ id: "one", capability: "mock", after: [] }],
    output: "one",
    maxSteps: 1,
    timeoutMs: 1000,
    maxTokens: 16384,
  };
  for (const prefix of ["", "a"]) {
    const input = prefix + "😄".repeat(8190);
    const result = await runNetwork(plan, input, registry);
    const expected = "Mock: " + prefix + "😄".repeat(prefix ? 8188 : 8189);
    assert.equal(result.output.length, expected.length);
    assert.equal(result.output, expected);
    assert.equal(result.tokens, [...expected].length);
  }
});
