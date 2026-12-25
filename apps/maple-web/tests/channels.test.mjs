import assert from "node:assert/strict";
import test from "node:test";
import { peerChannel, mcpChannel } from "../dist/channels.js";
import { peer, receiptBytes } from "../dist/peers.js";
import { readTool } from "../dist/providers.js";

const origin = "https://partner.test:4433";
const signal = new AbortController().signal;
const request = {
  id: "a",
  address: "support#partner.test",
  capability: "lookup",
  input: "delivery",
};
const signature = Buffer.alloc(64).toString("base64");
const reply = { text: "ready", signature };
const version = "2025-06-18";
const init = {
  jsonrpc: "2.0",
  id: 1,
  method: "initialize",
  params: { protocolVersion: version },
};
const notification = { jsonrpc: "2.0", method: "notifications/initialized" };

function inspect(url, options, path) {
  assert.equal(url, origin + path);
  assert.equal(options.method, "POST");
  assert.equal(options.mode, "cors");
  assert.equal(options.credentials, "omit");
  assert.equal(options.redirect, "error");
  assert.equal(options.referrerPolicy, "no-referrer");
  assert.equal(options.cache, "no-store");
  assert.ok(options.signal instanceof AbortSignal);
  const headers = new Headers(options.headers);
  assert.equal(headers.get("content-type"), "application/json");
  return headers;
}

test("reject noncanonical and non-HTTPS targets before fetch", (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () =>
    Response.json(reply),
  );
  for (const target of [
    "http://partner.test",
    origin + "/",
    origin + "?x",
    origin + "#",
    "https://user@partner.test",
    "bad",
  ]) {
    for (const channel of [peerChannel, mcpChannel])
      assert.throws(() => channel(target), TypeError);
  }
  assert.equal(fetch.mock.callCount(), 0);
});

test("delegate exactly the approved request and verify its signed receipt", async (t) => {
  const { publicKey, privateKey } = await crypto.subtle.generateKey(
    "Ed25519",
    false,
    ["sign", "verify"],
  );
  let approved;
  const send = t.mock.method(globalThis, "fetch", async (url, options) => {
    const headers = inspect(url, options, "/delegate");
    assert.equal(headers.get("accept"), "application/json");
    assert.deepEqual(JSON.parse(options.body), approved);
    const bytes = await crypto.subtle.sign(
      "Ed25519",
      privateKey,
      receiptBytes(approved, "ready"),
    );
    return Response.json({
      text: "ready",
      signature: Buffer.from(bytes).toString("base64"),
    });
  });
  const handler = peer(
    { ...request, key: publicKey },
    async (req) => {
      approved = req;
      return true;
    },
    peerChannel(origin),
  );
  assert.deepEqual(await handler({ input: request.input, signal }), {
    text: "ready",
    tokens: 0,
  });
  assert.equal(send.mock.callCount(), 1);
});

test("reject malformed receipts, invalid HTTP, oversized body and bad UTF-8", async (t) => {
  const headers = { "Content-Type": "application/json" };
  const responses = [
    ...[
      null,
      {},
      { ...reply, extra: true },
      { ...reply, text: 42 },
      { ...reply, signature: signature.slice(1) },
      { ...reply, signature: signature.slice(0, -3) + "B==" },
    ].map((value) => Response.json(value)),
    Response.json(reply, { status: 201 }),
    new Response(null, { status: 302 }),
    new Response(JSON.stringify(reply)),
    new Response(JSON.stringify(reply), {
      headers: { "content-type": "application/jsonp" },
    }),
    new Response("{", { headers }),
    new Response(
      Buffer.concat([
        Buffer.from('{"text":"'),
        Buffer.from([255]),
        Buffer.from('","signature":"' + signature + '"}'),
      ]),
      { headers },
    ),
    new Response(JSON.stringify(reply) + " ".repeat(131072), { headers }),
  ];
  t.mock.method(globalThis, "fetch", async () => responses.shift());
  const send = peerChannel(origin);
  for (let i = responses.length; i > 0; i--)
    await assert.rejects(send(request, signal), TypeError);
});

test("pre-abort avoids dispatch and mid-read abort cancels the reader", async (t) => {
  const controller = new AbortController();
  let cancelled = false;
  const fetch = t.mock.method(
    globalThis,
    "fetch",
    async () =>
      new Response(
        new ReadableStream(
          {
            pull() {
              controller.abort();
            },
            cancel() {
              cancelled = true;
            },
          },
          { highWaterMark: 0 },
        ),
        { headers: { "content-type": "application/json" } },
      ),
  );
  const send = peerChannel(origin);
  await assert.rejects(send(request, AbortSignal.abort()), {
    name: "AbortError",
  });
  assert.equal(fetch.mock.callCount(), 0);
  await assert.rejects(send(request, controller.signal), {
    name: "AbortError",
  });
  assert.ok(cancelled);
});

test("readTool carries a single session through approval and exactly one call", async (t) => {
  const methods = [];
  let approved = false;
  const results = [
    {
      protocolVersion: version,
      capabilities: { tools: {} },
      serverInfo: { name: "support", version: "1" },
    },
    {
      tools: [
        {
          name: "lookup",
          annotations: { readOnlyHint: true },
          inputSchema: { type: "object", properties: {} },
        },
      ],
    },
    { content: [{ type: "text", text: "done" }] },
  ];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    const headers = inspect(url, options, "/mcp");
    const { method, id } = JSON.parse(options.body);
    methods.push(method);
    assert.equal(headers.get("accept"), "application/json, text/event-stream");
    assert.equal(
      headers.get("mcp-protocol-version"),
      id === 1 ? null : version,
    );
    assert.equal(headers.get("mcp-session-id"), id === 1 ? null : "abc");
    if (!id) return new Response(null, { status: 202 });
    if (id === 3) assert.ok(approved);
    return Response.json(
      { jsonrpc: "2.0", id, result: results[id - 1] },
      { headers: id === 1 ? { "Mcp-Session-Id": "abc" } : {} },
    );
  });
  const send = mcpChannel(origin);
  assert.equal(
    await readTool("lookup", {}, send, async () => (approved = true), signal),
    "done",
  );
  await assert.rejects(send(init, signal), TypeError);
  assert.deepEqual(methods, [
    "initialize",
    "notifications/initialized",
    "tools/list",
    "tools/call",
  ]);
});

test("reject missing, invalid or replaced sessions, concurrent reuse and nonempty notifications", async (t) => {
  let response;
  const fetch = t.mock.method(globalThis, "fetch", async () => response);
  for (const id of [null, "a b", "a, b", "a".repeat(257)]) {
    response = Response.json(
      {},
      { headers: id ? { "Mcp-Session-Id": id } : {} },
    );
    await assert.rejects(mcpChannel(origin)(init, signal), TypeError);
  }
  for (const invalid of [
    new Response("x", { status: 202 }),
    new Response(null, { status: 204 }),
    Response.json({}),
    new Response(null, { status: 202, headers: { "Mcp-Session-Id": "other" } }),
  ]) {
    const send = mcpChannel(origin);
    response = Response.json(
      { jsonrpc: "2.0", id: 1, result: {} },
      { headers: { "Mcp-Session-Id": "abc" } },
    );
    const pending = send(init, signal);
    await assert.rejects(send(init, signal), TypeError);
    await pending;
    response = invalid;
    await assert.rejects(send(notification, signal), TypeError);
    await assert.rejects(send(notification, signal), TypeError);
  }
  assert.equal(fetch.mock.callCount(), 12);
});

test("a stalled POST inherits a bounded timeout without retries", async (t) => {
  const deadline = new AbortController();
  t.mock.method(AbortSignal, "timeout", (ms) => {
    assert.ok(ms > 0 && ms <= 10000);
    return deadline.signal;
  });
  const fetch = t.mock.method(
    globalThis,
    "fetch",
    (_, options) =>
      new Promise((_, reject) => {
        options.signal.addEventListener(
          "abort",
          () => reject(options.signal.reason),
          { once: true },
        );
      }),
  );
  const pending = peerChannel(origin)(request, signal);
  deadline.abort(new DOMException("Timed out", "TimeoutError"));
  await assert.rejects(pending, { name: "TimeoutError" });
  assert.equal(fetch.mock.callCount(), 1);
});
