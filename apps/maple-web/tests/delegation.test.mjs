import test from "node:test";
import assert from "node:assert/strict";
import { runNetwork } from "../dist/network.js";
import { supervisor } from "../dist/supervisor.js";
import { peer, receiptBytes } from "../dist/peers.js";

const plan = {
  version: 1,
  name: "office",
  timeoutMs: 2000,
  maxSteps: 1,
  maxTokens: 30,
  nodes: [{ id: "lead", capability: "lead", after: [] }],
  output: "lead",
};
function run(handler, options = {}) {
  return runNetwork(plan, "original", new Map([["lead", handler]]), options);
}
const decision = (option, tokens = 2) => ({
  text: JSON.stringify(option),
  tokens,
});
test("a bounded model delegates only its selected input and uses the returned evidence", async () => {
  let visits = 0;
  const specialist = async (ctx) => {
    assert.equal(ctx.input, "approved excerpt");
    assert.deepEqual(Object.keys(ctx.results), []);
    assert.equal(ctx.maxTokens, 28);
    visits++;
    return { text: "found", tokens: 5 };
  };
  const lead = supervisor(
    async (ctx) => {
      assert.equal(ctx.input, "original");
      if (!visits)
        return decision({ delegate: "search", input: "approved excerpt" });
      assert.equal(ctx.maxTokens, 23);
      assert.equal(ctx.results.search, "found");
      return decision({ answer: "ready" });
    },
    new Map([["search", specialist]]),
  );
  assert.deepEqual(await run(lead), { output: "ready", steps: 1, tokens: 9 });
  assert.equal(visits, 1);
});
test("deny malformed, unknown, over-budget and repeated delegations", async () => {
  for (const reply of [
    decision({ delegate: "missing", input: "a" }),
    decision({ delegate: "search", input: "a", answer: "b" }),
    decision({ answer: "" }),
    decision({ delegate: "search", input: "a" }, 31),
    { text: "invalid", tokens: 1 },
  ]) {
    let calls = 0;
    const lead = supervisor(
      async () => reply,
      new Map([
        [
          "search",
          async () => {
            calls++;
          },
        ],
      ]),
    );
    await assert.rejects(run(lead));
    assert.equal(calls, 0);
  }
  let calls = 0;
  const lead = supervisor(
    async () => decision({ delegate: "search", input: "a" }),
    new Map([
      [
        "search",
        async () => {
          calls++;
          return { text: "x", tokens: 1 };
        },
      ],
    ]),
  );
  await assert.rejects(run(lead));
  assert.equal(calls, 1);
});
test("abort during a model decision never starts the requested tool", async () => {
  const ac = new AbortController();
  let calls = 0;
  const lead = supervisor(
    async () => {
      ac.abort();
      return decision({ delegate: "search", input: "a" });
    },
    new Map([
      [
        "search",
        async () => {
          calls++;
        },
      ],
    ]),
  );
  await assert.rejects(run(lead, { signal: ac.signal }));
  assert.equal(calls, 0);
});

test("pinned peer requires fresh consent and a signed response matching the request", async () => {
  const keys = await crypto.subtle.generateKey("Ed25519", false, [
    "sign",
    "verify",
  ]);
  let approvals = 0,
    calls = 0,
    mode = "ok",
    prior;
  const transport = async (req) => {
    calls++;
    if (mode === "replay") return prior;
    const text = "confirmed";
    const bytes = receiptBytes(
      mode === "substitute" ? { ...req, input: "different" } : req,
      text,
    );
    const signature = await crypto.subtle.sign(
      "Ed25519",
      keys.privateKey,
      bytes,
    );
    prior = { text, signature };
    return mode === "alter" ? { text: "different", signature } : prior;
  };
  const info = {
    address: "catalog#supplier.example",
    capability: "lookup",
    key: keys.publicKey,
  };
  const handler = peer(
    info,
    async (req) => {
      approvals++;
      assert.equal(req.input, "original");
      assert.equal(req.address, info.address);
      return mode !== "deny";
    },
    transport,
  );
  assert.equal((await run(handler)).output, "confirmed");
  for (mode of ["replay", "alter", "substitute", "deny"])
    await assert.rejects(run(handler));
  assert.equal(approvals, 5);
  assert.equal(calls, 4);
  for (const address of [
    "research||supplier.example",
    "https://supplier.example",
    "catalog#bad",
    "catalog#supplier.example/",
  ]) {
    assert.throws(() =>
      peer({ ...info, address }, async () => true, transport),
    );
  }
});
