import { serveAgent } from "./agents.js";
import { validate, type Prediction } from "./inference.js";
import { gpuScores } from "./gpu.js";
import { wasmScores } from "./wasm.js";

serveAgent(validate, async ({ packed, columns, backend }): Promise<Prediction> => {
  const data = new Float64Array(Uint8Array.from(atob(packed), (c) => c.charCodeAt(0)).buffer);
  const row = (i: number) => Array.from(data.subarray(i * columns, (i + 1) * columns));
  const features = row(0);
  const weights = Array.from({ length: data.length / columns - 1 }, (_, i) => row(i + 1));
  if (backend !== "wasm") {
    try {
      const scores = await gpuScores(weights, features);
      if (scores.length !== weights.length || !scores.every(Number.isFinite))
        throw new Error("Invalid GPU scores");
      return { backend: "webgpu", scores };
    } catch (error) {
      if (backend === "webgpu") throw error;
    }
  }
  return { backend: "wasm", scores: await wasmScores(weights, features) };
});
