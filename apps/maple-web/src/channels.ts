import type { peer } from "./peers.js";
import type { Transport } from "./providers.js";

const maxBytes = 128 * 1024;
const timeoutMs = 10000;
const version = "2025-06-18";
const json = "application/json";

function check(valid: unknown): asserts valid {
  if (!valid) throw new TypeError("Invalid HTTPS channel exchange");
}

function endpoint(origin: string, path: string) {
  const url = new URL(origin);
  check(url.protocol === "https:" && url.origin === origin);
  return origin + path;
}

async function read(
  response: Response,
  empty: boolean,
  signal: AbortSignal,
): Promise<unknown> {
  const reader = response.body?.getReader();
  const cancel = () => {
    void reader?.cancel().catch(() => {
      /* Already errored during abort. */
    });
  };
  signal.addEventListener("abort", cancel, { once: true });
  try {
    signal.throwIfAborted();
    check(!response.redirected && response.status === (empty ? 202 : 200));
    if (!reader) {
      check(empty);
      return;
    }
    if (!empty)
      check(
        /^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(
          response.headers.get("content-type") ?? "",
        ),
      );
    const decoder = new TextDecoder("utf-8", { fatal: true });
    let bytes = 0;
    let text = "";
    for (;;) {
      const { done, value } = await reader.read();
      signal.throwIfAborted();
      if (done) break;
      bytes += value.byteLength;
      check(bytes <= (empty ? 0 : maxBytes));
      text += decoder.decode(value, { stream: true });
    }
    if (empty) return;
    try {
      return JSON.parse(text + decoder.decode());
    } catch {
      throw new TypeError("Invalid channel JSON");
    }
  } catch (error) {
    cancel();
    throw error;
  } finally {
    signal.removeEventListener("abort", cancel);
    reader?.releaseLock();
  }
}

async function post(
  url: string,
  body: unknown,
  parent: AbortSignal,
  mcp = false,
  session?: string,
  empty = false,
) {
  parent.throwIfAborted();
  const signal = AbortSignal.any([parent, AbortSignal.timeout(timeoutMs)]);
  const data = JSON.stringify(body);
  check(new TextEncoder().encode(data).length <= maxBytes);
  const response = await fetch(url, {
    method: "POST",
    mode: "cors",
    redirect: "error",
    credentials: "omit",
    referrerPolicy: "no-referrer",
    cache: "no-store",
    signal,
    headers: {
      "Content-Type": json,
      Accept: mcp ? "application/json, text/event-stream" : json,
      ...(session
        ? { "Mcp-Session-Id": session, "MCP-Protocol-Version": version }
        : {}),
    },
    body: data,
  });
  const value = await read(response, empty, signal);
  return { value, id: response.headers.get("Mcp-Session-Id") };
}

/** Pass a trusted configured origin. peer() owns consent and signature verification. */
export function peerChannel(origin: string): Parameters<typeof peer>[2] {
  const url = endpoint(origin, "/delegate");
  return async (request, signal) => {
    const { value } = await post(url, request, signal);
    check(
      value &&
        typeof value === "object" &&
        Object.keys(value).length === 2 &&
        "text" in value &&
        typeof value.text === "string" &&
        "signature" in value &&
        typeof value.signature === "string" &&
        /^[A-Za-z0-9+/]{85}[AQgw]==$/.test(value.signature),
    );
    return {
      text: value.text,
      signature: Uint8Array.from(atob(value.signature), (c) => c.charCodeAt(0))
        .buffer,
    };
  };
}

/** One readTool() per trusted origin and session. No concurrent sends or retries. */
export function mcpChannel(origin: string): Transport {
  const url = endpoint(origin, "/mcp");
  const methods = [
    "initialize",
    "notifications/initialized",
    "tools/list",
    "tools/call",
  ];
  let session: string | undefined;
  let next = 0;
  return async (body, signal) => {
    const step = next;
    check(
      step < methods.length &&
        body &&
        typeof body === "object" &&
        "method" in body &&
        body.method === methods[step] &&
        "jsonrpc" in body &&
        body.jsonrpc === "2.0",
    );
    next = methods.length; // Keep the session closed while pending and after failure.
    const { value, id } = await post(
      url,
      body,
      signal,
      true,
      session,
      step === 1,
    );
    if (step === 0) {
      check(id && /^[!-~]{1,256}$/.test(id) && !id.includes(","));
      session = id;
    } else check(id === null || id === session);
    next = step + 1;
    return value;
  };
}
