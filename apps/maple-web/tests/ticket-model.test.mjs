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

const regressionV1 = {
  billing: [
    "Can you send my April receipt?",
    "Please explain this fee on my statement.",
    "The bank shows you charged me three times.",
    "Can you email a revised invoice?",
    "Do you accept payment by check?",
    "I want my money back.",
    "My refund still isn't here.",
    "How much is the annual renewal?",
  ],
  access: [
    "I can't remember my username.",
    "The reset link is broken.",
    "How can I change my password?",
    "Please help me sign into the dashboard.",
    "The portal says my account is suspended.",
    "I am stuck on the LOGIN page!",
    "My verification text never showed up.",
    "My credentials no longer work.",
  ],
  delivery: [
    "Is the parcel on its way?",
    "When will my order reach me?",
    "The courier went to another apartment.",
    "Why hasn't the package left the warehouse?",
    "My tracking link is broken.",
    "Can I choose a different shipping method?",
    "Nobody brought my groceries.",
    "Why was this delivered next door?",
  ],
};

const heldOutV2 = {
  billing: [
    "Can you reverse the charge from last week?",
    "My card was declined at checkout.",
    "Is tax included in this price?",
    "I'd like to switch my subscription to monthly.",
    "How much do I owe on my bill?",
    "Which department handles billing disputes?",
  ],
  access: [
    "When I log on, the page freezes.",
    "Why am I locked out again?",
    "I need to update my authentication method.",
    "Where do I find the six-digit code?",
    "Access to reports was revoked yesterday.",
    "I've forgotten my PIN.",
  ],
  delivery: [
    "Can you track this for me?",
    "I need to update my address.",
    "My shipment went to a different city.",
    "You promised delivery by Friday!",
    "Nothing has arrived so far.",
    "Has my replacement been shipped yet?",
  ],
};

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
