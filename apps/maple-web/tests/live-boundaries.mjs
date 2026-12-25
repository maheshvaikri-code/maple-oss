import assert from "node:assert/strict";
import { request } from "node:https";

// Authenticate the lab certificates with this client's private CA list only.
export async function boundaries(lab) {
  const { origin, mcpOrigin, peerOrigin, certificates } = lab;
  const call = (base, path, body, headers = {}) =>
    new Promise((resolve, reject) => {
      const target = new URL(base);
      const req = request(
        {
          host: "127.0.0.1",
          port: target.port,
          servername: target.hostname,
          method: body ? "POST" : "GET",
          path,
          ca: certificates,
          headers: {
            host: target.host,
            origin,
            "content-type": "application/json",
            accept: "application/json, text/event-stream",
            ...headers,
          },
        },
        (res) => {
          const chunks = [];
          res.on("data", (d) => chunks.push(d));
          res.on("end", () =>
            resolve({
              code: res.statusCode,
              headers: res.headers,
              body: Buffer.concat(chunks).toString(),
            }),
          );
        },
      );
      req.setTimeout(3500, () => req.destroy(new Error("request timeout")));
      req.on("error", reject);
      req.end(body ? JSON.stringify(body) : undefined);
    });
  for (const base of [origin, peerOrigin, mcpOrigin]) {
    assert.equal(
      (await call(base, "/", undefined, { host: "other.localhost" })).code,
      403,
    );
    assert.equal((await call(base, "/../private.pem")).code, 404);
  }
  for (const [base, path] of [
    [origin, "/draft"],
    [peerOrigin, "/delegate"],
    [mcpOrigin, "/mcp"],
  ]) {
    const denied = await call(
      base,
      path,
      {},
      { origin: "https://untrusted.invalid" },
    );
    assert.equal(denied.code, 403);
    assert.equal(denied.headers["access-control-allow-origin"], undefined);
    assert.equal(
      (await call(base, path, {}, { "content-type": "text/plain" })).code,
      415,
    );
  }
  const init = {
    jsonrpc: "2.0",
    id: 1,
    method: "initialize",
    params: {
      protocolVersion: "2025-06-18",
      capabilities: {},
      clientInfo: { name: "probe", version: "1" },
    },
  };
  for (const params of [
    { protocolVersion: init.params.protocolVersion, clientInfo: { name: 123 } },
    { ...init.params, capabilities: [] },
    { ...init.params, clientInfo: { name: "bad", version: " " } },
    { ...init.params, clientInfo: { name: "x".repeat(129), version: "1" } },
  ]) {
    const refused = await call(mcpOrigin, "/mcp", { ...init, params });
    assert.equal(refused.code, 400);
    assert.equal(refused.headers["mcp-session-id"], undefined);
  }
  const response = await call(mcpOrigin, "/mcp", init);
  assert.equal(response.code, 200);
  const headers = {
    "mcp-session-id": response.headers["mcp-session-id"],
    "mcp-protocol-version": "2025-06-18",
  };
  const read = {
    jsonrpc: "2.0",
    id: 3,
    method: "tools/call",
    params: { name: "lookup", arguments: { category: "Billing" } },
  };
  assert.ok((await call(mcpOrigin, "/mcp", read, headers)).code >= 400);
  assert.ok(
    (await call(mcpOrigin, "/mcp", read, { "mcp-session-id": "unknown" }))
      .code >= 400,
  );
  const req = {
    address: "catalog#partner.localhost",
    capability: "lookup",
    id: crypto.randomUUID(),
    input: "Billing",
  };
  assert.equal(
    (
      await call(peerOrigin, "/delegate", {
        ...req,
        input: "arbitrary private data",
      })
    ).code,
    400,
  );
  assert.equal((await call(peerOrigin, "/delegate", req)).code, 200);
  assert.equal((await call(peerOrigin, "/delegate", req)).code, 409);
  assert.equal(
    (await call(origin, "/draft", { category: "Billing" })).code,
    403,
  );
  console.log(
    "TLS checks passed: exact hosts, origin, MIME, MCP session order, peer replay refusal and protected stream.",
  );
}
