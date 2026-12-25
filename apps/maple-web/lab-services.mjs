// Local integration services. No durable state or user-configurable upstream.
import { randomUUID, sign } from "node:crypto";
import { request } from "node:http";
import { once } from "node:events";
import { receiptBytes } from "./dist/peers.js";

const topics = new Map([
  [
    "Billing",
    "Check the invoice date and amount. Never request full card details.",
  ],
  [
    "Access",
    "Use the password reset page. Never ask for a password or a verification code.",
  ],
  [
    "Delivery",
    "Review the carrier tracking page before reporting a missing parcel.",
  ],
]);
export const schema = {
  title: "Request a support policy",
  fields: [
    {
      id: "category",
      type: "select",
      label: "Category",
      options: [...topics.keys()],
    },
  ],
  submit: "Review request",
};
const version = "2025-06-18";
export function json(res, data) {
  res.writeHead(200, { "content-type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(data));
}
function exact(value, ...fields) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    Object.keys(value).length === fields.length &&
    fields.every((k) => Object.hasOwn(value, k))
  );
}
function refuse(res, code = 400) {
  res.writeHead(code).end();
}
function prune(entries) {
  for (const [key, row] of entries)
    if (row.expires <= Date.now()) entries.delete(key);
}

export function catalog(key) {
  const seen = new Map();
  return (data, res) => {
    prune(seen);
    if (
      !exact(data, "id", "address", "capability", "input") ||
      data.address !== "catalog#partner.localhost" ||
      data.capability !== "lookup" ||
      !topics.has(data.input) ||
      typeof data.id !== "string" ||
      !/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(
        data.id,
      )
    )
      return refuse(res);
    if (seen.has(data.id)) return refuse(res, 409);
    if (seen.size >= 256) return refuse(res, 429);
    seen.set(data.id, { expires: Date.now() + 120000 });
    const text = data.input;
    json(res, {
      text,
      signature: sign(null, receiptBytes(data, text), key).toString("base64"),
    });
  };
}

const tool = {
  name: "lookup",
  description: "Return local policy for one support category.",
  annotations: { readOnlyHint: true, destructiveHint: false },
  inputSchema: {
    type: "object",
    properties: { category: { type: "string" } },
    required: ["category"],
    additionalProperties: false,
  },
};
export function tools() {
  const sessions = new Map();
  return (body, res, headers) => {
    prune(sessions);
    if (body?.jsonrpc !== "2.0" || typeof body.method !== "string")
      return refuse(res);
    const { id, method, params } = body;
    const sid = headers["mcp-session-id"];
    const notify = method === "notifications/initialized";
    if (
      !notify &&
      (!exact(body, "id", "jsonrpc", "method", "params") ||
        !(Number.isSafeInteger(id) || typeof id === "string"))
    )
      return refuse(res);
    const reply = (result) => json(res, { jsonrpc: "2.0", id, result });
    if (method === "initialize") {
      if (
        sid ||
        !exact(params, "protocolVersion", "capabilities", "clientInfo") ||
        params.protocolVersion !== version ||
        !exact(params.capabilities) ||
        !exact(params.clientInfo, "name", "version") ||
        ![params.clientInfo.name, params.clientInfo.version].every(
          (value) =>
            typeof value === "string" &&
            value.length <= 128 &&
            value.trim().length > 0,
        )
      )
        return refuse(res);
      if (sessions.size >= 64) return refuse(res, 429);
      const token = randomUUID();
      sessions.set(token, {
        phase: "notifications/initialized",
        expires: Date.now() + 60000,
      });
      res.setHeader("Mcp-Session-Id", token);
      return reply({
        protocolVersion: version,
        serverInfo: { name: "maple-policy", version: "1" },
        capabilities: { tools: {} },
      });
    }
    const session = sessions.get(sid);
    if (!session) return refuse(res, 404);
    if (session.phase !== method || headers["mcp-protocol-version"] !== version)
      return refuse(res, 409);
    if (notify) {
      if (!exact(body, "method", "jsonrpc")) return refuse(res);
      session.phase = "tools/list";
      return res.writeHead(202).end();
    }
    if (method === "tools/list") {
      if (!exact(params)) return refuse(res);
      session.phase = "tools/call";
      return reply({ tools: [tool] });
    }
    sessions.delete(sid);
    if (
      !exact(params, "name", "arguments") ||
      params.name !== "lookup" ||
      !exact(params.arguments, "category") ||
      !topics.has(params.arguments.category)
    )
      return json(res, {
        jsonrpc: "2.0",
        id,
        error: { code: -32602, message: "Unsupported policy read" },
      });
    return reply({
      content: [{ type: "text", text: topics.get(params.arguments.category) }],
    });
  };
}

export function model(enabled, nonce) {
  let busy = false;
  const attempts = [];
  return async (body, res, headers) => {
    if (!enabled || headers["x-maple-token"] !== nonce) return refuse(res, 403);
    if (!exact(body, "category") || !topics.has(body.category))
      return refuse(res);
    while (attempts.length && attempts[0] <= Date.now() - 60000)
      attempts.shift();
    if (busy || attempts.length >= 6) return refuse(res, 429);
    attempts.push(Date.now());
    busy = true;
    const abort = new AbortController();
    const signal = AbortSignal.any([abort.signal, AbortSignal.timeout(30000)]);
    res.once("close", () => abort.abort());
    try {
      // One direct socket per request. Never inherit a proxy or follow redirects.
      const response = await new Promise((resolve, reject) => {
        const req = request(
          {
            hostname: "127.0.0.1",
            port: 6930,
            path: "/v1/chat/completions",
            agent: false,
            method: "POST",
            signal,
            headers: { "content-type": "application/json" },
          },
          resolve,
        );
        req.once("error", reject);
        req.end(
          JSON.stringify({
            model: "qwen3-8b",
            stream: true,
            stream_options: { include_usage: true },
            max_tokens: 128,
            temperature: 0,
            messages: [
              {
                role: "user",
                content:
                  "Write one brief customer support reply in English. Use only this policy and do not claim any action was performed. " +
                  topics.get(body.category) +
                  " /no_think",
              },
            ],
          }),
        );
      });

      if (
        response.statusCode !== 200 ||
        !/^text\/event-stream(?:;|$)/i.test(
          response.headers["content-type"] ?? "",
        )
      ) {
        response.destroy();
        abort.abort();
        return refuse(res, 502);
      }
      res.writeHead(200, {
        "content-type": "text/event-stream; charset=utf-8",
      });
      let size = 0;
      for await (const bytes of response) {
        signal.throwIfAborted();
        if ((size += bytes.length) > 1048576) throw Error("Oversized response");
        if (!res.write(bytes)) await once(res, "drain", { signal });
      }
      res.end();
    } catch {
      if (res.headersSent) res.destroy();
      else refuse(res, 502);
    } finally {
      abort.abort();
      busy = false;
    }
  };
}
