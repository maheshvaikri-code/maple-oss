import assert from "node:assert/strict";
import test from "node:test";
import { assessComparison, assessSummary } from "../dist/evaluate.js";
import { taskFor, resultFor } from "../dist/protocol.js";
import { roles } from "../dist/types.js";

const data = {
  budgetCents: 20,
  maxDays: 3,
  offers: [
    { name: "Private A", cents: 20, days: 1, approved: true },
    { name: "Private B", cents: 10, days: 3, approved: true },
    { name: "Private C", cents: 10, days: 2, approved: true },
    { name: "Private D", cents: 10, days: 2, approved: true },
    { name: "Private E", cents: 1, days: 1, approved: false },
  ],
};

function run(winner, overrides = {}, input = data) {
  const id = crypto.randomUUID();
  const checks = roles.map((role, i) => {
    const task = taskFor(role, input, id);
    const passed = overrides[role] ?? [true, true, true, true, role !== "policy"];
    return { role, task, passed, result: resultFor(task, passed), durationMs: i + 1.3 };
  });
  return { id, checks, winner, durationMs: 5, startedMs: 100 };
}

test("grade price, delivery and stable ties independently of reported eligibility", () => {
  const spans = roles.map((agent, i) => ({ agent, grade: "pass", durationMs: i + 1 }));
  assert.deepEqual(assessComparison(data, run(2)), { grade: "pass", spans });
  for (const winner of [0, 1, 3])
    assert.deepEqual(assessComparison(data, run(winner)), { grade: "mismatch", spans });
});

test("detect incorrect vectors even when the winning offer is unchanged", () => {
  for (const role of roles) {
    const observed = run(2, { [role]: [false, true, true, true, role !== "policy"] });
    const { grade, spans } = assessComparison(data, observed);
    assert.equal(grade, "mismatch");
    assert.deepEqual(
      spans.filter((span) => span.grade === "mismatch").map((s) => s.agent),
      [role],
    );
  }
});

test("distinguish legitimate misses from incorrect rejections", () => {
  const denied = { cost: [false, false, false, false, true] };
  const input = { ...data, budgetCents: 1 };
  assert.equal(assessComparison(input, run(null, denied, input)).grade, "pass");
  assert.equal(assessComparison(data, run(null, denied)).grade, "mismatch");
});

test("reject invalid runs and valid runs bound to a different request", () => {
  assert.throws(() => assessComparison(data, run(4)), TypeError);
  assert.throws(() => assessComparison({ ...data, maxDays: 4 }, run(2)), TypeError);
});

test("grade sum and bounds separately without inventing timings", () => {
  const correct = { sum: 1, min: -5, max: 3 };
  for (const [change, sum, bounds] of [
    [{}, "pass", "pass"],
    [{ sum: 0 }, "mismatch", "pass"],
    [{ min: -4 }, "pass", "mismatch"],
    [{ max: 4 }, "pass", "mismatch"],
  ]) {
    assert.deepEqual(assessSummary([3, -5, 3], { ...correct, ...change }), {
      grade: sum === "pass" && bounds === "pass" ? "pass" : "mismatch",
      spans: [
        { agent: "sum", grade: sum, durationMs: null },
        { agent: "bounds", grade: bounds, durationMs: null },
      ],
    });
  }
  assert.throws(() => assessSummary([], correct));
});
