/**
 * Trusted host callbacks own destinations, credentials, transport byte limits,
 * deadlines (signal), and cancellation of I/O. Return decoded JSON data only.
 * Use an isolated MCP session per read. No retries or persisted approvals.
 * TypeError means invalid input or reply, Error means callback failure or
 * denial, AbortError means cancellation. Never relay raw provider failures.
 * See tests/providers.test.mjs for runnable wire fixtures.
 */
export type Transport = (
  body: unknown,
  signal: AbortSignal,
) => Promise<unknown>;
type Fields = Record<string, unknown>;
const maxText = 16384;
const maxTokens = 16384;
function check(ok: unknown): asserts ok {
  if (!ok) throw new TypeError("Invalid provider data");
}
function record(value: unknown): Fields {
  check(
    value &&
      typeof value === "object" &&
      !Array.isArray(value) &&
      (Object.getPrototypeOf(value) === Object.prototype ||
        Object.getPrototypeOf(value) === null),
  );
  return value as Fields;
}
function single(value: unknown) {
  check(Array.isArray(value) && value.length === 1);
  return record(value[0]);
}
function text(value: unknown, limit = maxText) {
  check(typeof value === "string" && value.length <= limit && value.trim());
  return value;
}
function request(prompt: string, limit: number) {
  text(prompt);
  check(Number.isInteger(limit) && limit >= 1 && limit <= maxTokens);
}

/** Deterministic offline echo. One mock token per Unicode code point. */
export function mockModel(prompt: string, limit: number) {
  request(prompt, limit);
  let text = "";
  let tokens = 0;
  for (const point of "Mock: " + prompt) {
    if (tokens === limit || text.length + point.length > maxText) break;
    text += point;
    tokens++;
  }
  return { text, tokens };
}

async function invoke(signal: AbortSignal, run: () => Promise<unknown>) {
  const cancelled = new DOMException("Provider cancelled", "AbortError");
  if (signal.aborted) throw cancelled;
  let abort: () => void;
  const stopped = new Promise<void>((resolve) => {
    abort = () => resolve();
  });
  signal.addEventListener("abort", abort!, { once: true });
  try {
    const value = await Promise.race([run(), stopped]);
    if (signal.aborted) throw cancelled;
    return value;
  } catch {
    throw signal.aborted ? cancelled : new Error("Provider callback failed");
  } finally {
    signal.removeEventListener("abort", abort!);
  }
}

/**
 * Non-streaming chat completions, one stopped assistant text message.
 * max_tokens caps generation. Returned usage must also fit the total
 * allowance (1..16384 including the prompt). Hosts enforce billing limits.
 */
export async function complete(
  prompt: string,
  model: string,
  limit: number,
  send: Transport,
  signal: AbortSignal,
) {
  request(prompt, limit);
  check(
    typeof model === "string" &&
      /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(model),
  );
  const body = {
    model,
    messages: [{ role: "user", content: prompt }],
    max_tokens: limit,
  };
  const reply = record(await invoke(signal, () => send(body, signal)));
  check(!("error" in reply));
  const choice = single(reply.choices);
  const message = record(choice.message);
  check(
    choice.finish_reason === "stop" &&
      message.role === "assistant" &&
      message.tool_calls == null &&
      message.function_call == null &&
      message.refusal == null,
  );
  const { prompt_tokens, completion_tokens, total_tokens } = record(
    reply.usage,
  );
  check(
    typeof prompt_tokens === "number" &&
      Number.isSafeInteger(prompt_tokens) &&
      prompt_tokens >= 0 &&
      typeof completion_tokens === "number" &&
      Number.isSafeInteger(completion_tokens) &&
      completion_tokens > 0 &&
      total_tokens === prompt_tokens + completion_tokens &&
      total_tokens <= limit,
  );
  return { text: text(message.content), tokens: total_tokens };
}

const version = "2025-06-18";
function identifier(value: unknown) {
  check(
    typeof value === "string" &&
      /^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}$/.test(value) &&
      !(value in Object.prototype) &&
      value !== "prototype",
  );
}
function validateSchema(
  value: unknown,
  args: Readonly<Record<string, string>>,
) {
  const schema = record(value);
  check(
    Object.keys(schema).every((key) =>
      ["type", "properties", "additionalProperties", "required"].includes(key),
    ),
  );
  check(
    schema.type === "object" &&
      (!("additionalProperties" in schema) ||
        schema.additionalProperties === false),
  );
  const properties = record(schema.properties);
  check(Object.keys(properties).length <= 16);
  for (const [name, definition] of Object.entries(properties)) {
    identifier(name);
    const field = record(definition);
    check(
      field.type === "string" &&
        Object.keys(field).every(
          (key) => key === "type" || key === "description",
        ),
    );
    if ("description" in field) text(field.description, 1024);
  }
  const required = "required" in schema ? schema.required : [];
  check(
    Array.isArray(required) &&
      required.length <= 16 &&
      new Set(required).size === required.length,
  );
  for (const name of required) {
    identifier(name);
    check(Object.hasOwn(args, name));
  }
  check(Object.keys(args).every((name) => Object.hasOwn(properties, name)));
}

/**
 * MCP 2025-06-18: initialize, notifications/initialized (undefined or null),
 * one tools/list page (1..64), tools/call yielding one text item (1..16384).
 * Accept only explicit readOnlyHint and flat string properties (up to 16,
 * 1024 characters each). Reject undeclared arguments and unsupported constraints.
 * Hints are assertions, so hosts must independently trust the server and tool.
 */
export async function readTool(
  name: string,
  args: Record<string, string>,
  send: Transport,
  approve: (
    name: string,
    args: Readonly<Record<string, string>>,
  ) => Promise<boolean>,
  signal: AbortSignal,
) {
  identifier(name);
  check(Object.keys(record(args)).length <= 16);
  const snapshot = Object.freeze({ ...args });
  for (const [key, value] of Object.entries(snapshot)) {
    identifier(key);
    text(value, 1024);
  }
  const post = (body: Fields) =>
    invoke(signal, () => send({ jsonrpc: "2.0", ...body }, signal));
  async function rpc(id: number, method: string, params: Fields) {
    const reply = record(await post({ id, method, params }));
    check(
      reply.jsonrpc === "2.0" &&
        reply.id === id &&
        !("error" in reply) &&
        !("method" in reply),
    );
    return record(reply.result);
  }
  const init = await rpc(1, "initialize", {
    protocolVersion: version,
    capabilities: {},
    clientInfo: { name: "maple-web", version: "1" },
  });
  check(init.protocolVersion === version);
  record(record(init.capabilities).tools);
  const server = record(init.serverInfo);
  text(server.name, 128);
  text(server.version, 128);
  check((await post({ method: "notifications/initialized" })) == null);
  const list = await rpc(2, "tools/list", {});
  const tools = list.tools;
  check(
    !("nextCursor" in list) &&
      Array.isArray(tools) &&
      tools.length >= 1 &&
      tools.length <= 64,
  );
  const matches = tools.map(record).filter((tool) => tool.name === name);
  const tool = single(matches);
  const flags = record(tool.annotations);
  check(
    flags.readOnlyHint === true &&
      (!("destructiveHint" in flags) || flags.destructiveHint === false),
  );
  validateSchema(tool.inputSchema, snapshot);
  if ((await invoke(signal, () => approve(name, snapshot))) !== true)
    throw new Error("Tool approval denied");
  const result = await rpc(3, "tools/call", { name, arguments: snapshot });
  check(!("isError" in result) || result.isError === false);
  const item = single(result.content);
  check(item.type === "text");
  return text(item.text);
}
