import { regressionV1, heldOutV2 } from "./ticket-fixtures.mjs";
import assert from "node:assert/strict";
import test from "node:test";
import { MODEL_ID, ticketFeatures, ticketLabel } from "../dist/ticket-model.js";

function classify(text) {
  const { weights, features } = ticketFeatures(text);
  return ticketLabel(weights.map((row) => row.reduce((sum, w, i) => sum + w * features[i], 0)));
}

test("reject malformed and oversized tickets before scoring", () => {
  for (const value of [
    null,
    {},
    42,
    "",
    "  ",
    "abc\n",
    "x\0",
    "a\u202e",
    "a".repeat(501),
    "😊".repeat(501),
  ]) {
    assert.throws(() => ticketFeatures(value), TypeError);
  }
  assert.equal(classify("x"), "uncertain");
  assert.equal(classify("😊".repeat(500)), "uncertain");
});

test("reject invalid model scores", () => {
  for (const scores of [
    null,
    [],
    [0, 0],
    Array(3),
    [0, 0, NaN],
    [0, Infinity, 0],
    [-1, 0, 0],
    [0, 2, 0],
  ]) {
    assert.throws(() => ticketLabel(scores), TypeError);
  }
});

test("bounded inputs are reproducible across calls and isolated from callers", () => {
  const input = ticketFeatures("INVOICE invoice!");
  assert.deepEqual(input, ticketFeatures("invoice"));
  assert.ok(input.features.length > 0 && input.features.length <= 128);
  assert.equal(input.weights.length, 3);
  for (const row of input.weights) {
    assert.equal(row.length, input.features.length);
    assert.ok(Math.abs(Math.hypot(...row) - 1) < 1e-6);
    row.fill(0);
  }
  assert.equal(classify("invoice"), "billing");
});

test("abstain for unknown and ambiguous tickets", () => {
  for (const text of [
    "What are your opening hours?",
    "Merci beaucoup",
    "Refund and password",
    "Invoice or tracking?",
    "login delivery",
  ]) {
    assert.equal(classify(text), "uncertain", text);
  }
  assert.equal(ticketLabel([0.4, 0.4, 0]), "uncertain");
  assert.equal(ticketLabel([0.01, 0, 0]), "uncertain");
});

for (const [name, dataset] of Object.entries({ regressionV1, heldOutV2 })) {
  test(`synthetic English tickets ${name} beat the majority baseline and meet 85% accuracy`, (t) => {
    assert.equal(MODEL_ID, "maple-ticket-en-v1");
    const groups = Object.entries(dataset);
    const total = groups.flatMap(([, cases]) => cases).length;
    const baseline = Math.max(...groups.map(([, cases]) => cases.length));
    const correct = groups.reduce(
      (sum, [expected, cases]) =>
        sum + cases.filter((text) => classify(text) === expected).length,
      0,
    );
    t.diagnostic(
      `${MODEL_ID} correct ${correct}/${total}, majority baseline ${baseline}/${total}`,
    );
    assert.ok(total >= 18 && correct > baseline && correct / total >= 0.85);
  });
}
