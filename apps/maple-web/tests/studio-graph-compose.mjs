import assert from "node:assert/strict";
import { compose } from "../../../tools/studio/graph-compose.js";

const parent = {
  graph: {
    version: 1,
    name: "dispatch",
    entry: "review",
    inputs: ["cost"],
    nodes: { review: { next: "close" }, close: { next: "__end__" } },
    state: { cost: "integer" },
    required_stages: ["edge.traverse"],
  },
  effects: [],
  positions: { close: [14, 16] },
  policy: {
    schema: 1,
    revision: "base",
    tenant: "studio",
    stages: ["edge.traverse"],
    rules: [
      {
        id: "hold",
        stage: "edge.traverse",
        target: "review:close",
        effect: "deny",
        when: { key: "cost", op: "gt", value: 900 },
      },
    ],
  },
};
const child = {
  graph: {
    version: 1,
    name: "risk",
    entry: "start",
    inputs: ["amount"],
    nodes: {
      start: { fork: ["verify", "audit"], join: "route" },
      verify: { writes: ["ok"] },
      audit: {},
      route: {
        select: "status",
        writes: ["status"],
        routes: { pass: "pay", manual: "__end__" },
      },
      pay: { next: "__end__" },
    },
    state: { amount: "integer", ok: "boolean", status: "string" },
    required_stages: ["node.enter"],
  },
  effects: ["pay"],
  positions: { start: [100, 100] },
  policy: {
    schema: 1,
    revision: "r1",
    tenant: "studio",
    stages: ["node.enter", "edge.traverse"],
    rules: [
      {
        id: "high",
        stage: "node.enter",
        target: "pay",
        effect: "require_approval",
        when: { key: "amount", op: "gte", value: 100 },
      },
      {
        id: "bad",
        stage: "edge.traverse",
        target: "pay:__end__",
        effect: "deny",
        when: { key: "ok", op: "eq", value: false },
      },
    ],
  },
};
const mapping = { amount: "cost" };
const insert = (
  p = parent,
  c = child,
  after = "review",
  prefix = "risk",
  map = mapping,
) => compose(p, c, after, prefix, map);
const original = structuredClone([parent, child]);
const result = insert();
assert.deepEqual([parent, child], original);
assert.equal(result.graph.nodes.review.next, "risk_start");
assert.deepEqual(result.graph.nodes.risk_start, {
  fork: ["risk_verify", "risk_audit"],
  join: "risk_route",
});
assert.deepEqual(result.graph.nodes.risk_route, {
  select: "risk_status",
  writes: ["risk_status"],
  routes: { pass: "risk_pay", manual: "close" },
});
assert.equal(result.graph.nodes.risk_pay.next, "close");
assert.deepEqual(result.effects, ["risk_pay"]);
assert.deepEqual(result.graph.state, {
  cost: "integer",
  risk_status: "string",
  risk_ok: "boolean",
});
assert.deepEqual(result.graph.required_stages, ["edge.traverse", "node.enter"]);
assert.deepEqual(result.policy.stages, ["edge.traverse", "node.enter"]);
assert.deepEqual(
  result.policy.rules.map((r) => [r.id, r.effect, r.target, r.when.key]),
  [
    ["hold", "deny", "review:risk_start", "cost"],
    ["risk_high", "require_approval", "risk_pay", "cost"],
    ["risk_bad", "deny", "risk_pay:close", "risk_ok"],
  ],
);
const twice = insert(result, child, "close", "next");
assert.equal(twice.graph.nodes.next_pay.next, "__end__");
assert.deepEqual(twice.effects, ["risk_pay", "next_pay"]);
assert.throws(() => insert(result), /already/);
assert.throws(() => insert(result, child, "risk_route"), /sequential/);
assert.throws(() => insert(parent, child, "review", "__proto__"), /prefix/i);
assert.throws(() => insert(parent, child, "review", "risk", {}), /input/i);
assert.throws(
  () => insert(parent, child, "review", "risk", { amount: "constructor" }),
  /input/i,
);
function unsafe(change, pattern) {
  const [p, c] = structuredClone(original);
  change(p, c);
  assert.throws(() => insert(p, c), pattern);
}
unsafe((p) => (p.graph.state.cost = "boolean"), /input/i);
unsafe((p) => (p.graph.state.risk_status = "string"), /already/);
unsafe((p) => (p.policy.rules[0].id = "risk_high"), /already/);
unsafe((p, c) => c.graph.nodes.verify.writes.push("amount"), /writes/);
unsafe((p, c) => delete c.policy.rules[1].target, /target/);
unsafe((p, c) => (c.policy.rules[0].when.key = "step_count"), /counter/);
unsafe((p) => (p.policy.rules[0].when.key = "visit_count"), /counter/);
unsafe((p, c) => (c.policy.tenant = "other"), /tenant/);
const bounded = structuredClone(child);
bounded.graph.max_steps = 12;
assert.equal(insert(parent, bounded).graph.max_steps, 12);
assert.deepEqual([parent, child], original);
console.log(
  "Composition passed · typed bindings, two inserts, fork, join, selector, terminal rewiring, mapped rules, effects, collisions, limits and isolation",
);
