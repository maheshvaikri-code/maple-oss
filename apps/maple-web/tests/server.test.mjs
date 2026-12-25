import test from "node:test";
import assert from "node:assert/strict";
import { request } from "node:http";
import { start } from "../serve.mjs";

test("serve only fixed assets, for this loopback origin", async (t) => {
  const server = await start(0);
  t.after(() => server.close());
  const { port, address } = server.address();
  assert.equal(address, "127.0.0.1");
  const url = "http://127.0.0.1:" + port;
  const page = await fetch(url);
  assert.equal(page.status, 200);
  const policy = page.headers.get("content-security-policy");
  assert.match(policy, /connect-src 'none'/);
  assert.match(policy, /worker-src 'self'/);
  assert.match(policy, /frame-ancestors 'none'/);
  assert.equal(page.headers.get("x-content-type-options"), "nosniff");
  for (const path of [
    "/package.json",
    "/src/app.ts",
    "/dist/types.d.ts",
    "/.git",
    "/%2F..%2F",
    "/dist/../serve.mjs",
  ]) {
    assert.equal((await fetch(url + path)).status, 404);
  }
  assert.equal((await fetch(url, { method: "POST" })).status, 405);
  const status = await new Promise((resolve, reject) => {
    request(url, { headers: { host: "other.invalid" } }, (response) => {
      response.resume();
      resolve(response.statusCode);
    })
      .on("error", reject)
      .end();
  });
  assert.equal(status, 403);
});
