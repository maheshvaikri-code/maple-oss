import assert from "node:assert/strict";
import test from "node:test";
import { streamChat } from "../dist/stream.js";

const model = "qwen3-8b";
const usage = {
  prompt_tokens: 36,
  completion_tokens: 5,
  total_tokens: 41,
  tokens_per_second: 25,
};
function frame(delta, finish_reason = null, extra = {}) {
  return {
    id: "chatcmpl-test",
    object: "chat.completion.chunk",
    created: 1798228338,
    model,
    choices: [{ index: 0, delta, finish_reason }],
    x_mcb_cache_hit: true,
    ...extra,
  };
}
const say = (content) => frame({ content });
const stop = frame({}, "stop", { usage });
const final = frame({}, null, { choices: [], usage });
const done = "[DONE]";
const encode = (s) => new TextEncoder().encode(s);
const wire = (frames) =>
  frames
    .map(
      (f) =>
        "data: " + (typeof f === "string" ? f : JSON.stringify(f)) + "\r\n\r\n",
    )
    .join("");
function read(frames, onText = () => {}, limit = 41) {
  return streamChat(
    new Response(wire(frames)).body,
    model,
    limit,
    onText,
    new AbortController().signal,
  );
}

test("requires a single consistent stopped assistant, usage and terminal marker", async () => {
  const start = say("ok");
  for (const frames of [
    [start, done],
    [start, stop],
    [start, stop, done, done],
    [start, stop, start, done],
    [start, stop, final, done],
    [start, final, done],
    [start, frame({}, "stop"), done],
    [start, { ...stop, id: "other" }, done],
    [{ ...start, model: "other" }, stop, done],
    [{ ...start, error: "failed" }, stop, done],
    [{ ...start, object: "other" }, stop, done],
    [{ ...start, usage }, stop, done],
    [start, frame({}, "length", { usage }), done],
    [{ ...start, choices: [...start.choices, ...start.choices] }, stop, done],
    [{ ...start, choices: [{ ...start.choices[0], index: 1 }] }, stop, done],
    [say(" "), stop, done],
    [say(null), stop, done],
    ["{broken", stop, done],
  ])
    await assert.rejects(read(frames), TypeError);
  for (const bad of [
    { total_tokens: 40 },
    { prompt_tokens: -1, total_tokens: 4 },
    { completion_tokens: 0, total_tokens: 36 },
    { completion_tokens: 4.5, total_tokens: 40.5 },
  ])
    await assert.rejects(
      read([start, { ...stop, usage: { ...usage, ...bad } }, done]),
      TypeError,
    );
  for (const limit of [0, 40, 41.5, 16385])
    await assert.rejects(
      read([start, stop, done], undefined, limit),
      TypeError,
    );
});

test("rejects unsupported deltas and malformed reasoning before disclosure", async () => {
  for (const delta of [
    { role: "user" },
    { tool_calls: [] },
    { function_call: {} },
    { reasoning_content: "hidden" },
    { refusal: "no" },
    { content: 42 },
  ]) {
    const seen = [];
    await assert.rejects(
      read([frame({ content: "hidden", ...delta }), stop, done], (s) =>
        seen.push(s),
      ),
      TypeError,
    );
    assert.deepEqual(seen, []);
  }
  for (const parts of [
    ["<thi"],
    ["<think>hidden"],
    ["<think></think>", "<think>hidden</think>visible"],
    ["<think>hidden<think>inner</think>secret"],
    ["<think>hidden</think>"],
    ["<think></think><think>hidden</think>"],
  ]) {
    const seen = [];
    await assert.rejects(
      read([...parts.map(say), stop, done], (s) => seen.push(s)),
      TypeError,
    );
    assert.deepEqual(seen, []);
  }
});

test("local stop usage and final usage-only variants support bytewise UTF-8, CRLF and split think tags", async () => {
  for (const tail of [[stop], [frame({}, "stop"), final]]) {
    const bytes = encode(
      wire([
        frame({ role: "assistant", content: "" }),
        ...[" \n<th", "ink>", "private", "</thi", "nk>\n", "🍁", " ready"].map(
          say,
        ),
        ...tail,
        done,
      ]),
    );
    let i = 0;
    const body = new ReadableStream({
      pull(controller) {
        if (i === bytes.length) controller.close();
        else controller.enqueue(bytes.subarray(i, ++i));
      },
    });
    const seen = [];
    const result = await streamChat(
      body,
      model,
      41,
      (s) => seen.push(s),
      new AbortController().signal,
    );
    assert.deepEqual(seen, ["🍁", " ready"]);
    assert.deepEqual(result, { text: seen.join(""), tokens: 41 });
    assert.equal(body.locked, false);
  }
});

test("bounds output, lines, frames and bytes", async () => {
  const max = "x".repeat(16384);
  assert.equal((await read([say(max), stop, done])).text, max);
  for (const frames of [
    [say(max + "x")],
    [say("x".repeat(32768))],
    Array(4097).fill(say("")),
    Array(100).fill({ ...say(""), padding: max }),
  ]) {
    const seen = [];
    await assert.rejects(
      read([...frames, say("unexpected"), stop, done], (s) => seen.push(s)),
      TypeError,
    );
    assert.deepEqual(seen, []);
  }
});

test("cancels an open reader on invalid bytes, framing, callback failure or abort", async () => {
  for (const mode of ["utf8", "framing", "callback", "pre", "idle", "mid"]) {
    const controller = new AbortController();
    let cancelled = false;
    const seen = [];
    const body = new ReadableStream({
      start(c) {
        if (mode === "utf8") c.enqueue(Uint8Array.of(255, 10));
        else if (mode === "framing") c.enqueue(encode("event: error\n\n"));
        else if (mode !== "idle")
          c.enqueue(
            encode(wire([say("first"), say("second")]).replaceAll("\r", "")),
          );
      },
      cancel() {
        cancelled = true;
      },
    });
    if (mode === "pre") controller.abort();
    const result = streamChat(
      body,
      model,
      41,
      (s) => {
        seen.push(s);
        if (mode === "callback") throw new Error("callback");
        controller.abort();
      },
      controller.signal,
    );
    if (mode === "idle") controller.abort();
    await assert.rejects(
      result,
      mode === "callback"
        ? /callback/
        : ["utf8", "framing"].includes(mode)
          ? TypeError
          : { name: "AbortError" },
    );
    assert.deepEqual(seen, ["mid", "callback"].includes(mode) ? ["first"] : []);
    assert.equal(cancelled, true);
    assert.equal(body.locked, false);
  }
});
