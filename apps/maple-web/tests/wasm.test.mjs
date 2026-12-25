import test from "node:test";
import assert from "node:assert/strict";
import { wasmScores } from "../dist/wasm.js";

test("rejects invalid dimensions, missing entries and unbounded values", async () => {
  const oversized = Array(129).fill(0);
  for (const [weights, features] of [
    [null, [0]],
    [[[1], [2]], null],
    [[[1]], [0]],
    [Array(9).fill([1]), [1]],
    [[[], []], []],
    [[oversized, oversized], oversized],
    [[[1], [2, 3]], [1]],
    [[[1], null], [1]],
    [Array(2), [1]],
    [[[1], [2]], Array(1)],
  ]) {
    await assert.rejects(wasmScores(weights, features), RangeError);
  }
  for (const invalid of [NaN, Infinity, -Infinity, 100.01, -101, "1", null]) {
    await assert.rejects(wasmScores([[1], [invalid]], [1]), RangeError);
    await assert.rejects(wasmScores([[1], [2]], [invalid]), RangeError);
  }
});

test("computes signed row dot products in isolated calls", async () => {
  assert.deepEqual(
    await Promise.all([
      wasmScores(
        [
          [2, -0.5, 3],
          [-2, 0, 1],
        ],
        [-1, 4, 0.5],
      ),
      wasmScores([[-100], [100]], [100]),
    ]),
    [
      [-2.5, 2.5],
      [-10000, 10000],
    ],
  );
});

test("agrees with scalar multiplication at maximum shape", async () => {
  const features = Array.from({ length: 128 }, (_, i) => (i - 64) / 7);
  const weights = Array.from({ length: 8 }, (_, r) =>
    features.map((_, i) => ((r + i) % 11) - 5),
  );
  const expected = weights.map((row) =>
    row.reduce((sum, value, i) => sum + value * features[i], 0),
  );
  const actual = await wasmScores(weights, features);
  assert.equal(actual.length, expected.length);
  for (const [i, score] of actual.entries()) assert.ok(Math.abs(score - expected[i]) < 0.001);
});
