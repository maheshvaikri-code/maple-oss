import test from "node:test";
import assert from "node:assert/strict";
import { layout } from "../../maple/designer/static/canvas.js";

test("fork order, implicit join and routes survive sorted JSON keys", () => {
  const graph = {
    entry: "start",
    nodes: {
      a: {}, b: {}, end: { next: "__end__" },
      join: { select: "decision", routes: { clear: "pay", flagged: "end" } },
      pay: { next: "__end__" }, start: { fork: ["b", "a"], join: "join" },
    },
  };
  const { points, links } = layout(graph, {});
  assert.equal(points.get("start")[0], points.get("join")[0]);
  assert.ok(points.get("b")[0] < points.get("a")[0]);
  assert.equal(points.get("b")[1], points.get("a")[1]);
  assert.ok(points.get("join")[1] > points.get("b")[1]);
  assert.ok(points.get("pay")[0] < points.get("end")[0]);
  assert.equal(links.length, 8);
  assert.deepEqual(links.filter(l => l.to === "join").map(l => l.from), ["b", "a"]);
  assert.equal(links.find(l => l.to === "end").label, "flagged");
});

test("inherited names, cycles, incomplete routes and saved positions", () => {
  const nodes = { ["__proto__"]: { next: "constructor" }, constructor: { next: "__proto__" },
    orphan: { next: "missing" } };
  const saved = Object.freeze({ ["__proto__"]: Object.freeze([12, 40]) });
  const { points, links } = layout({ entry: "__proto__", nodes }, saved);
  assert.deepEqual(points.get("__proto__"), [12, 40]);
  assert.ok(points.get("constructor").every(Number.isFinite));
  assert.equal(links.length, 2);
  assert.equal(points.size, 3);
});

test("64 sequential nodes can be moved within the document limits", () => {
  const nodes = Object.fromEntries(Array.from({ length: 64 }, (_, i) =>
    ["n" + i, { next: i === 63 ? "__end__" : "n" + (i + 1) }]));
  const { points } = layout({ entry: "n0", nodes }, {});
  assert.ok(points.get("n63")[1] <= 5000);
  assert.ok(points.get("n63")[1] - points.get("n62")[1] > 68);
});

test("wide draft keeps every card inside the editable coordinate range", () => {
  const nodes = Object.fromEntries(Array.from({ length: 64 }, (_, i) => ["n" + i, {}]));
  const { points } = layout({ entry: "n0", nodes }, {});
  assert.equal(new Set([...points.values()].map(String)).size, 64);
  for (const pair of points.values()) {
    assert.ok(pair.every(value => value >= 0 && value <= 5000));
  }
});

test("shared route destinations retain every label on one connector", () => {
  const nodes = { start: { select: "choice", routes: { yes: "__end__", no: "__end__" } } };
  const { links } = layout({ entry: "start", nodes }, {});
  assert.deepEqual(links, [{ from: "start", to: "__end__", label: "yes / no" }]);
});
