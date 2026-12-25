import assert from "node:assert/strict";
import test from "node:test";
import { gpuScores } from "../dist/gpu.js";

const score = () => gpuScores([[1], [-1]], [2]);

function install(t, gpu) {
  const original = Object.getOwnPropertyDescriptor(globalThis, "navigator");
  Object.defineProperty(globalThis, "navigator", { configurable: true, value: { gpu } });
  t.after(() =>
    original
      ? Object.defineProperty(globalThis, "navigator", original)
      : delete globalThis.navigator,
  );
}

test("invalid dimensions and coefficients fail before adapter access", async (t) => {
  let calls = 0;
  install(t, {
    requestAdapter() {
      calls++;
    },
  });
  for (const [weights, features] of [
    [[[1]], [1]],
    [Array(9).fill([1]), [1]],
    [[[], []], []],
    [[[], [1]], [1]],
    [[[1], [1]], Array(129).fill(0)],
    [Array(2), [1]],
    [[[1], [1]], Array(1)],
    [[[Infinity], [1]], [1]],
    [[[1], [1]], [NaN]],
    [[[1], [101]], [1]],
    [[[1], [1]], [-101]],
    [[[1], [1]], ["2"]],
  ])
    await assert.rejects(gpuScores(weights, features), TypeError);
  assert.equal(calls, 0);
});

test("missing WebGPU rejects without fallback", async (t) => {
  install(t, undefined);
  await assert.rejects(score(), /unavailable/);
});
test("missing adapter rejects without fallback", async (t) => {
  install(t, { requestAdapter: async () => null });
  await assert.rejects(score(), /unavailable/);
});

test("a device arriving after timeout is destroyed", async (t) => {
  let resolveDevice;
  const pending = new Promise((resolve) => {
    resolveDevice = resolve;
  });
  const destroy = t.mock.fn();
  install(t, { requestAdapter: async () => ({ requestDevice: () => pending }) });
  t.mock.method(globalThis, "setTimeout", (callback) => setImmediate(callback));
  await assert.rejects(score(), { name: "TimeoutError" });
  resolveDevice({ destroy });
  await pending;
  assert.equal(destroy.mock.callCount(), 1);
});

test("partial allocation failure frees the first buffer and device", async (t) => {
  const dispose = t.mock.fn();
  const destroy = t.mock.fn();
  let calls = 0;
  const device = {
    destroy,
    createBuffer() {
      if (calls++) throw new Error("allocation failed");
      return { destroy: dispose };
    },
  };
  install(t, { requestAdapter: async () => ({ requestDevice: async () => device }) });
  await assert.rejects(score(), /allocation failed/);
  assert.equal(dispose.mock.callCount(), 1);
  assert.equal(destroy.mock.callCount(), 1);
});

// The fake supplies scores directly. Detaching the readback verifies
// the returned array remains usable after cleanup.
for (const invalid of [false, true]) {
  test(`dispatch ${invalid ? "validation failure" : "success"} releases all resources`, async (t) => {
    const mapped = new Float32Array([2, -2]).buffer;
    const destroy = t.mock.fn();
    const dispose = t.mock.fn();
    const noop = () => {};
    const device = {
      destroy,
      createBuffer: () => ({
        destroy: dispose,
        mapAsync: async () => {},
        getMappedRange: () => mapped,
      }),
      createShaderModule: noop,
      createComputePipelineAsync: async () => ({ getBindGroupLayout: noop }),
      createBindGroup: noop,
      createCommandEncoder: () => ({
        beginComputePass: () => ({
          setPipeline: noop,
          setBindGroup: noop,
          dispatchWorkgroups: noop,
          end: noop,
        }),
        copyBufferToBuffer: noop,
        finish: noop,
      }),
      queue: { writeBuffer: noop, submit: noop },
      pushErrorScope: noop,
      popErrorScope: async () => (invalid ? new Error("invalid submission") : null),
    };
    install(t, { requestAdapter: async () => ({ requestDevice: async () => device }) });
    if (invalid) await assert.rejects(score(), /dispatch failed/);
    else {
      const scores = await score();
      structuredClone(mapped, { transfer: [mapped] });
      assert.deepEqual(scores, [2, -2]);
    }
    assert.equal(dispose.mock.callCount(), 3);
    assert.equal(destroy.mock.callCount(), 1);
  });
}
