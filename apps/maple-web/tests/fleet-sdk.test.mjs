import test from "node:test";
import assert from "node:assert/strict";
import { signIn, FleetError } from "../dist/fleet.js";

const token = "a".repeat(64);
test("fleet confines the bearer to same-origin calls and clears it on logout", async (t) => {
  const calls = [];
  const run = {
    id: "run",
    actor: "alice",
    status: "interrupted",
    digest: "hash",
    parent: null,
    worker: "worker",
    tokens: 8,
    workflow: "support",
  };
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(options.mode, "same-origin");
    assert.equal(options.referrerPolicy, "same-origin");
    assert.equal(options.redirect, "error");
    assert.equal(options.credentials, "omit");
    assert.equal(
      options.headers.Authorization,
      calls.length ? "Bearer " + token : undefined,
    );
    calls.push([url, JSON.parse(options.body)]);
    return Response.json({
      token,
      ...run,
      frames: [],
      decision: null,
      events: [],
      branchable: [],
      rerunnable: [],
      ok: true,
    });
  });
  const client = await signIn("code");
  assert(!JSON.stringify(client).includes(token));
  const context = { topic: "access", units: 4 };
  assert.equal((await client.submit("support", context, "k")).id, "run");
  await client.get("run");
  await client.decide("run", "hash", false, "k2");
  await client.branch("run", "hash", 0, context, "k3");
  await client.dispatch("worker-1", true, 0);
  assert.deepEqual(await client.events(), []);
  await client.revoke("alice");
  await client.logout();
  await assert.rejects(client.snapshot(), { status: 401 });
  assert.deepEqual(calls, [
    ["/api/exchange", { assertion: "code" }],
    ["/api/submit", { workflow: "support", context, key: "k" }],
    ["/api/get", { id: "run" }],
    ["/api/decide", { id: "run", digest: "hash", approved: false, key: "k2" }],
    [
      "/api/branch",
      { id: "run", digest: "hash", index: 0, changes: context, key: "k3" },
    ],
    ["/api/dispatch", { worker: "worker-1", paused: true, revision: 0 }],
    ["/api/events", {}],
    ["/api/revoke", { actor: "alice" }],
    ["/api/logout", {}],
  ]);
});
test("invalid responses and revocation fail closed without echoing secrets", async (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", async () => {
    calls++;
    return calls < 3
      ? Response.json({ token })
      : Response.json({ error: token }, { status: 403 });
  });
  const client = await signIn("private");
  await assert.rejects(client.snapshot(), FleetError);
  await assert.rejects(
    client.snapshot(),
    (e) => e.status === 403 && !e.message.includes(token),
  );
  await assert.rejects(client.snapshot(), { status: 401 });
  assert.equal(calls, 3);
});
